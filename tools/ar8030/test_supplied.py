"""Synthetic roundtrip with actual supplied graphs/maps/masks. Not RF or video evidence."""
import json,unittest
from pathlib import Path
import numpy as np
import research_decoder as d
from supplied_receiver import SuppliedReceiver
P=Path(__file__).resolve().parent
from artifact_io import DEFAULT_TABLE
TABLE=DEFAULT_TABLE

class Encoder:
    def __init__(self,receiver):
        self.r=receiver;self.k=receiver.p['info'];m=receiver.p['checks'];rows=[]
        for i,cols in enumerate(receiver.bundle.code.rows):
            row=sum(1<<(int(j)-self.k) for j in cols if j>=self.k);rows.append(row|(1<<(m+i)))
        for j in range(m):
            found=next((i for i in range(j,m) if rows[i]>>j&1),None)
            if found is None:raise ValueError('parity submatrix not invertible')
            rows[j],rows[found]=rows[found],rows[j]
            for i in range(m):
                if i!=j and rows[i]>>j&1:rows[i]^=rows[j]
        self.inv=[row>>m for row in rows]
    def encode(self,information,target):
        word=np.zeros(2304,np.uint8);word[self.r.r['systematic_order']]=np.unpackbits(np.frombuffer(information,np.uint8),bitorder='big')
        rhs=target^self.r.bundle.code.syndrome(word);integer=int.from_bytes(np.packbits(rhs,bitorder='little').tobytes(),'little')
        word[self.k:]=[(r&integer).bit_count()%2 for r in self.inv]
        np.testing.assert_array_equal(self.r.bundle.code.syndrome(word),target)
        return word
    def bank(self,sequence,half,flips):
        payload=bytes(((sequence*37+i*13)&255) for i in range(160));hlen=12
        header=bytearray(b'\x58\x00\x00\x00'+bytes([sequence,0,6,1])+(4+(len(payload)<<12)).to_bytes(4,'little'))
        header[2:4]=d.crc16(header).to_bytes(2,'little');ap=bytearray([0,sequence,1,2,3,4]);ap[0]=d.ap_checksum(ap[1:])
        packet=bytes(header+ap+b'\x00\x00')+payload;p=self.r.p;glen=p['words_per_group']*p['info']//8
        flat=packet+bytes(p['capacity']-len(packet));groups=[None]*len(p['group_order']);at=0
        for g in p['group_order']:
            groups[g]=len(packet).to_bytes(2,'big')+bytes(3)+flat[at:at+glen-7]+bytes(2);at+=glen-7
        clear=b''.join(groups);native=bytearray(a^b for a,b in zip(clear,self.r.bundle.masks[half]))
        for g,start in enumerate(range(0,len(native),glen)):
            native[start+glen-2:start+glen]=(d.crc16(native[start:start+glen-2])^p['residues'][half][g]).to_bytes(2,'big')
        words=[];size=p['info']//8
        for w in range(p['words']):words.append(self.encode(bytes(native[w*size:(w+1)*size]),self.r.bundle.targets[half,w]))
        physical=np.zeros(len(self.r.bundle.map),np.uint8);physical[self.r.bundle.map]=np.asarray(words).ravel();lanes=physical.reshape(-1,self.r.bps)
        m=int(np.sqrt(p['qam']));axis=self.r.bps//2;invgray={i^(i>>1):i for i in range(m)};power=1<<np.arange(axis-1,-1,-1)
        ii=np.array([invgray[int(x)] for x in lanes[:,:axis]@power]);qq=np.array([invgray[int(x)] for x in lanes[:,axis:]@power])
        values=((2*ii+1-m)+1j*(2*qq+1-m))/np.sqrt(2*(m*m-1)/3)
        values*=1-2*flips.astype(int)
        return values.reshape(12,1536),payload

class SuppliedTests(unittest.TestCase):
    def test_actual_tables_synthetic_calibration_and_decode(self):
        rng=np.random.default_rng(8030304);results=[]
        for profile in ('MCS8','MCS10'):
            receiver=SuppliedReceiver(TABLE,profile);encoder=Encoder(receiver);flips=rng.integers(0,2,(2,12*1536),dtype=np.uint8);bursts=[];truth=[]
            for i in range(9):
                data=np.ones((26,1536),complex);payloads=[]
                for h in (0,1):data[2+12*h:14+12*h],payload=encoder.bank(2*i+h,h,flips[h]);payloads.append(payload)
                bursts.append(data);truth.append(payloads)
            with self.assertRaises(ValueError):receiver.decode(bursts[0])
            report=receiver.calibrate(np.array(bursts[:8]));self.assertTrue(report['calibration_pass']);self.assertEqual(report['valid_banks'],4)
            # Ninth burst was not used in calibration or its heldout gate.
            decoded=receiver.decode(bursts[8]);self.assertEqual([v['payload'] for v in decoded],truth[8]);self.assertEqual([v['sequence'] for v in decoded],[16,17])
            # Verify effective flips recovered (MCS8 null ambiguity resolved by transport CRC).
            np.testing.assert_array_equal(receiver.bundle.flips,flips)
            damaged=bursts[8].copy();bank=damaged[2:14];inner=1/np.sqrt(2*(receiver.p['qam']-1)/3)
            pos=tuple(np.argwhere(np.isclose(abs(bank.real),inner))[0]);bank[pos]=-np.sign(bank[pos].real)*.001+1j*bank[pos].imag
            corrected=receiver.decode(damaged)
            self.assertEqual([v['payload'] for v in corrected],truth[8])
            self.assertGreater(sum(v['iterations'] for v in corrected[0]['ldpc']),0)
            results.append({'profile':profile,'calibration':report,'separate_test_banks':2,'exact_test_payloads':2,'effective_flips_exact':True,'weak_sign_error_corrected':True})
            # A frozen wrong absolute mask must not silently produce a valid packet.
            corrupted=bytearray(receiver.bundle.masks[0]);corrupted[0]^=1;receiver.bundle.masks[0]=bytes(corrupted)
            with self.assertRaises(ValueError):receiver.decode(bursts[8])

if __name__=='__main__':unittest.main(verbosity=2)
