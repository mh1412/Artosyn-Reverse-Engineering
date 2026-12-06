"""Synthetic IQ -> acquisition -> supplied tables -> independently constructed MAC bytes."""
import json,unittest
import numpy as np
from pathlib import Path
import research_decoder as d
from supplied_receiver import SuppliedReceiver
from test_supplied import Encoder,TABLE
P=Path(__file__).resolve().parent

def fch_data(profile,tables,rng):
    pp=tables['pilots'];mapping=np.array(pp['fch_replica_map']).reshape(192,8);white=np.array(pp['fch_whitening']).reshape(2,1536);out=[]
    marker='00110' if profile=='MCS8' else '11001'
    for j in range(2):
        b=rng.integers(0,2,192,dtype=np.uint8)
        if j==0:
            for k,bit in zip([782,805,816,993,1107],marker):
                group=int(np.where(mapping==k)[0][0]);b[group]=int(bit)^white[j,k]
        tones=np.zeros(1536);tones[mapping]=1-2*b[:,None].astype(int);tones*=1-2*white[j].astype(int);out.append(tones)
    return out

def render(data,rng):
    fs=22.4e6;h=6500;f=3.21*fs/d.N;y=np.zeros(h+d.C+25*d.L+d.N+128,complex)
    channel=np.exp(1j*(.2+.0002*d.K))*(1+.0001*d.K)
    spec=np.zeros(d.N,complex);even=d.K%2==0;spec[d.K[even]%d.N]=np.sqrt(2)*(1-2*rng.integers(0,2,even.sum()))*channel[even]
    training=np.fft.ifft(spec);y[h-2*d.N:h-d.N]=training;y[h-d.N:h]=training
    for j in range(26):
        lay=d.layout(j);spec=np.zeros(d.N,complex);active=np.zeros(1728,complex);active[~lay['reserved']]=data[j];active[np.searchsorted(d.K,lay['strong_k'])]=lay['sign'];spec[d.K%d.N]=active*channel
        useful=np.fft.ifft(spec);t=h+j*d.L;y[t:t+d.C]=useful[-d.C:];y[t+d.C:t+d.L]=useful
    return y*np.exp(2j*np.pi*f*(np.arange(len(y))-h)/fs),fs

class IQTests(unittest.TestCase):
    def test_both_profiles_full_pipeline(self):
        rng=np.random.default_rng(14196);rows=[]
        for profile in ('MCS8','MCS10'):
            receiver=SuppliedReceiver(TABLE,profile);encoder=Encoder(receiver);flips=rng.integers(0,2,(2,18432),dtype=np.uint8);received=[];truth=[]
            for i in range(9):
                data=np.zeros((26,1536),complex);data[:2]=fch_data(profile,receiver.tables,rng);payloads=[]
                for half in (0,1):data[2+12*half:14+12*half],b=encoder.bank(2*i+half,half,flips[half]);payloads.append(b)
                iq,fs=render(data,rng);front=d.frontend(iq,fs)
                self.assertTrue(front['accepted']);self.assertEqual(front['modulation']['order'],receiver.p['qam'])
                self.assertEqual(front['marker_unqualified'],'00110' if profile=='MCS8' else '11001')
                self.assertEqual([r['replica_disagreements'] for r in receiver.fch(front['data'])],[0,0])
                received.append(front['data']);truth.append(payloads)
            receiver.calibrate(received[:8]);decoded=receiver.decode(received[8]);self.assertEqual([r['payload'] for r in decoded],truth[8])
            rows.append({'profile':profile,'synthetic_iq_bursts':9,'acquired':9,'calibration_bursts':8,'independent_test_banks':2,'exact_mac_payloads':2,'source':'synthetic supplied graph/map/mask; not received RF or decoded video','working_rate_hypothesis':22.4e6})
if __name__=='__main__':unittest.main(verbosity=2)
