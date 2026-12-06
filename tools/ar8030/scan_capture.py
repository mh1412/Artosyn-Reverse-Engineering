"""Bounded exploratory envelope acquisition; no source labels or profile changes."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from scipy.ndimage import binary_closing
import research_decoder as d
from artifact_io import sha, load_capture
P=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument('capture',type=Path);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--max-windows',type=int,default=192);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    x,meta=load_capture(a.capture);fs=meta['sample_rate'];target=22.4e6
    if not 1<=a.max_windows<=100000:raise ValueError('invalid window bound')
    y=resample_poly(x,7,10);hop=128
    power=np.mean(abs(y[:len(y)//hop*hop].reshape(-1,hop))**2,axis=1);floor=float(np.quantile(power,.1));mask=binary_closing(power>3*floor,structure=np.ones(9))
    edges=np.diff(np.r_[False,mask,False].astype(int));starts=np.flatnonzero(edges==1)*hop;ends=np.flatnonzero(edges==-1)*hop
    windows=[(int(s),int(e)) for s,e in zip(starts,ends) if .0024<(e-s)/target<.0045][:a.max_windows]
    settings={'capture_sha256':sha(a.capture),'working_rate_hypothesis':target,'input_rate':fs,'threshold_noise_factor':3,'noise_quantile':.1,'noise_power':floor,'envelope_block_samples':hop,'gap_close_blocks':9,'window_duration_seconds':[.0024,.0045],'windows':windows,'max_windows':a.max_windows,'scope':'Bounded full-width acquisition using a decode-validated 22.4MS/s effective rate, not a measured converter clock. No source labels used.'}
    (a.out/'PLAN.json').write_text(json.dumps(settings,indent=2)+'\n');rows=[]
    for i,(s,e) in enumerate(windows):
        lo=max(0,s-256);hi=min(len(y),e+2048)
        try:
            r=d.frontend(y[lo:hi],target);data=r.pop('data');r['window']=i;r['start_resampled']=lo
            if r['accepted']:np.save(a.out/f'burst-{i:03d}.npy',data)
            # Preserve every trial's score, not just accepted bursts.
            rows.append(r)
        except ValueError as err:rows.append({'window':i,'start_resampled':lo,'accepted':False,'error':str(err)})
        print(i,rows[-1].get('accepted'),rows[-1].get('modulation',rows[-1].get('error')),flush=True)
    report={'status':'COMPLETE','windows':len(windows),'accepted_frontend':sum(r['accepted'] for r in rows),'full_decode':False,'rows':rows}
    (a.out/'RESULTS.json').write_text(json.dumps(report,indent=2)+'\n');print('accepted',report['accepted_frontend'],'/',len(windows))
if __name__=='__main__':main()
