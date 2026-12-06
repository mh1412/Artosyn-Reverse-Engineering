import json,unittest
from pathlib import Path
import numpy as np
import research_decoder as d

from artifact_io import DEFAULT_TABLE, table_bytes

class ResearchTests(unittest.TestCase):
    def test_noisy_qam_classification_uses_order_penalty(self):
        # A denser wrong constellation can have lower raw EVM. The supplied
        # classifier requires EVM*sqrt(order); noiseless points hid this bug.
        rng=np.random.default_rng(803020)
        axes=rng.integers(0,4,(10000,2))
        values=((2*axes[:,0]-3)+1j*(2*axes[:,1]-3))/np.sqrt(10)
        values+=.06*(rng.normal(size=len(values))+1j*rng.normal(size=len(values)))
        result=d.classify(values)
        self.assertLess(result['all_evm']['256'],result['all_evm']['16'])
        self.assertEqual(result['order'],16)

    def test_sequences_and_all_layouts(self):
        self.assertTrue(np.array_equal(d.sequence('01011011110',(2,3,10,11),4094)[:2047],d.sequence('01011011110',(2,3,10,11),4094)[2047:]))
        for j in range(26):
            p=d.layout(j);self.assertEqual(len(p['data_k']),1536);self.assertEqual(p['reserved'].sum(),192);self.assertEqual(len(p['strong_k']),96)
        # Literal first-row polarity/index values independently transcribed/calculated.
        self.assertEqual(d.layout(0)['strong_k'][0],-847)
        self.assertEqual(d.layout(1)['strong_k'][0],-856)

    def test_gray_truth_and_reliability(self):
        for order in (4,16,64,256):
            m=int(order**.5);n=m.bit_length()-1;den=np.sqrt(2*(m*m-1)/3)
            for i in range(m):
                for q in range(m):
                    z=(2*i+1-m+1j*(2*q+1-m))/den
                    r=d.gray_demap([z],order)
                    expected=[int(x) for x in f'{i^(i>>1):0{n}b}{q^(q>>1):0{n}b}']
                    self.assertEqual(r['bits'][0].tolist(),expected);self.assertLess(r['evm'],1e-12)
                    self.assertEqual((r['llr'][0]<0).tolist(),[bool(x) for x in expected])
        self.assertTrue(d.gray_demap([0+0j],16)['weak'].all())
        with self.assertRaises(ValueError):d.gray_demap([complex('nan')],16)

    def test_crc_and_ap(self):
        self.assertEqual(d.crc16(b'123456789'),0x31c3)
        self.assertEqual(d.ap_checksum([0]),0)
        self.assertEqual(d.ap_checksum([248]),0)
        self.assertEqual(d.ap_checksum([1]),4)
        self.assertEqual(d.ap_checksum([128]),49)

    def test_gf2_null_and_inconsistent(self):
        m=np.array([[1,1,0],[0,1,1],[1,0,1]],np.uint8);rhs=np.array([1,0,1],np.uint8)
        x,null,p=d.solve_gf2(m,rhs);self.assertEqual(len(p),2);self.assertEqual(len(null),1)
        np.testing.assert_array_equal(m@x%2,rhs);np.testing.assert_array_equal(m@null[0]%2,0)
        with self.assertRaises(ValueError):d.solve_gf2(m,np.array([1,0,0],np.uint8))

    def test_affine_bundled_graph(self):
        # Bundled graph regression, not an independent standard comparison.
        graph=json.loads(table_bytes(DEFAULT_TABLE))['mcs8']['graph']
        n=graph['n'];m=graph['m'];rows=graph['rows']
        code=d.AffineCode(rows,n);rng=np.random.default_rng(803010)
        word=rng.integers(0,2,n,dtype=np.uint8);target=code.syndrome(word)
        self.assertGreater(target.sum(),0)
        llr=(1-2*word.astype(int))*10.;llr[53]*=-.1
        result=code.decode(llr,target)
        self.assertTrue(result['valid']);np.testing.assert_array_equal(result['bits'],word)
        wrong=code.decode((1-2*word.astype(int))*10,np.zeros(m,np.uint8),iterations=0)
        self.assertFalse(wrong['valid'])

    def test_fch_whitening_replica_gate(self):
        rng=np.random.default_rng(8030);mapping=rng.permutation(1536).reshape(192,8);real=[];expected=[]
        for j in range(2):
            b=rng.integers(0,2,192);tones=np.zeros(1536)
            tones[mapping]=(1-2*b[:,None])
            tones*=1-2*d.A[(894+j+864-d.layout(j)['data_k'])%2047].astype(int)
            real.append(tones);expected.append(np.packbits(b,bitorder='big').tobytes().hex())
        r=d.fch_rows(real,mapping)
        self.assertEqual([x['coded_row_hex'] for x in r],expected)
        self.assertEqual([x['replica_disagreements'] for x in r],[0,0])
        bad=mapping.copy();bad[0,0]=bad[0,1]
        with self.assertRaises(ValueError):d.fch_rows(real,bad)

    def packet(self,count=1,sequence=250,payload=b'video-test-not-a-real-codec'):
        h=bytearray(8+4*count);h[:2]=b'\x58\x00';h[4]=sequence;h[5]=9;h[6]=6;h[7]=count
        if count:h[8:12]=(4+(2<<8)+(len(payload)<<12)).to_bytes(4,'little')
        h[2:4]=d.crc16(h).to_bytes(2,'little')
        ap=bytearray([0,sequence,13,47,29,55]);ap[0]=d.ap_checksum(ap[1:])
        return bytes(h+ap+b'\x00\x00')+(payload if count else b'')

    def test_mac_checks_reject_corruption(self):
        for count in (0,1):
            packet=self.packet(count);r=d.parse_mac(packet)
            self.assertEqual(r['sequence'],250)
            self.assertEqual(r['payload'],b'video-test-not-a-real-codec' if count else b'')
            for at in (0,2,4,6,7,8+4*count,9+4*count,14+4*count):
                bad=bytearray(packet);bad[at]^=1
                with self.assertRaises(ValueError):d.parse_mac(bad)
        # MAC header CRC does NOT protect arbitrary payload; transport CRC is separate.
        packet=bytearray(self.packet());packet[-1]^=1
        self.assertTrue(d.parse_mac(packet)['mac_checks_pass'])

    def test_transport_serialization_both_profiles_halves(self):
        rng=np.random.default_rng(20261204)
        for profile,p in d.PROFILE.items():
            for half in (0,1):
                length=p['words_per_group']*p['info']//8
                packet=self.packet();flat=packet+bytes(p['capacity']-len(packet))
                groups=[None]*len(p['group_order']);offset=0
                for i in p['group_order']:
                    groups[i]=len(packet).to_bytes(2,'big')+bytes(3)+flat[offset:offset+length-7]+bytes(2);offset+=length-7
                clear=b''.join(groups);native=[]
                for residue in p['residues'][half]:
                    body=rng.integers(0,256,length-2,dtype=np.uint8).tobytes();native.append(body+(d.crc16(body)^residue).to_bytes(2,'big'))
                native=b''.join(native);mask=bytes(a^b for a,b in zip(native,clear));words=[]
                for start in range(0,len(native),p['info']//8):
                    b=np.unpackbits(np.frombuffer(native[start:start+p['info']//8],np.uint8),bitorder='big');word=np.zeros(2304,np.uint8)
                    for i,v in enumerate(b):word[96*(i//96)+((55-i%96)%96 if profile=='MCS8' else (1+i%96)%96)]=v
                    words.append(word)
                result=d.reconstruct(words,profile,half,mask);self.assertEqual(result['payload'],b'video-test-not-a-real-codec')
                bad=[w.copy() for w in words];bad[0][55 if profile=='MCS8' else 1]^=1
                with self.assertRaisesRegex(ValueError,'transport'):d.reconstruct(bad,profile,half,mask)
                with self.assertRaises(ValueError):d.reconstruct(words,profile,half,mask[:-1])
                changed=bytearray(mask);changed[0]^=1
                with self.assertRaises(ValueError):d.reconstruct(words,profile,half,changed)

    def test_missing_bundle_fails(self):
        with self.assertRaises(ValueError):d.ProfileBundle({})
        with self.assertRaises(ValueError):d.ProfileBundle(dict(schema='ar8030-research-profile-v1',profile='MCS8',gather_map=[]))

    def test_synthetic_frontend(self):
        rng=np.random.default_rng(78031);fs=22.4e6;h=6500;f=3.21*fs/d.N
        y=np.zeros(h+d.C+25*d.L+d.N+128,complex);channel=np.exp(1j*(.2+.0002*d.K))*(1+.0001*d.K)
        # Training amplitude sqrt2 per documentation; unknown BPSK signs removed by squaring.
        spectrum=np.zeros(d.N,complex);even=d.K%2==0
        spectrum[d.K[even]%d.N]=np.sqrt(2)*(1-2*rng.integers(0,2,even.sum()))*channel[even]
        training=np.fft.ifft(spectrum);y[h-2*d.N:h-d.N]=training;y[h-d.N:h]=training
        expected=[]
        for j in range(26):
            lay=d.layout(j);spec=np.zeros(d.N,complex);active=np.zeros(len(d.K),complex)
            if j<2:data=1-2*rng.integers(0,2,1536)
            else:data=(2*rng.integers(0,4,1536)-3+1j*(2*rng.integers(0,4,1536)-3))/np.sqrt(10)
            active[~lay['reserved']]=data;active[np.searchsorted(d.K,lay['strong_k'])]=lay['sign'];spec[d.K%d.N]=active*channel
            useful=np.fft.ifft(spec);t=h+j*d.L;y[t:t+d.C]=useful[-d.C:];y[t+d.C:t+d.L]=useful;expected.append(data)
        y*=np.exp(2j*np.pi*f*(np.arange(len(y))-h)/fs)
        r=d.frontend(y,fs)
        self.assertTrue(r['accepted']);self.assertEqual(r['h'],h);self.assertAlmostEqual(r['cfo_hz'],f,places=5)
        self.assertEqual(r['modulation']['order'],16);self.assertLess(r['modulation']['evm'],1e-4)
        np.testing.assert_allclose(r['data'],expected,atol=1e-3)
        np.testing.assert_array_equal(d.gray_demap(r['data'][2:],16)['bits'],d.gray_demap(np.asarray(expected)[2:],16)['bits'])
        with self.assertRaises(ValueError):d.cp_acquire(np.zeros_like(y),fs)

if __name__=='__main__':unittest.main(verbosity=2)
