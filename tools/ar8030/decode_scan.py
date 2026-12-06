#!/usr/bin/env python3
"""Consume bounded frontend scan; calibrate supplied profiles and validate full banks.
Always retains invalid-bank/sequence gaps. Reconstructed codec config is separate.
"""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from supplied_receiver import SuppliedReceiver
from artifact_io import DEFAULT_TABLE, table_bytes

class VideoLedger:
    def __init__(self):self.last=None;self.video=bytearray();self.events=[];self.valid=0
    def gap(self,location,reason):self.events.append({'type':'gap','location':location,'video_offset':len(self.video),'reason':reason})
    def add(self,location,result):
        seq=result['sequence']
        if self.last is not None and seq!=(self.last+1)%256:self.gap(location,'nonconsecutive MAC sequence')
        self.last=seq;self.valid+=1;before=len(self.video)
        if result['port']==4:self.video.extend(result['payload'])
        self.events.append({'type':'valid_bank','location':location,'sequence':seq,'port':result['port'],'payload_bytes':len(result['payload']),'video_start':before,'video_end':len(self.video),'transport_crc_pass':True,'mac_checks_pass':True})

def main():
    ap=argparse.ArgumentParser();ap.add_argument('scan',type=Path);ap.add_argument('--tables',type=Path,default=DEFAULT_TABLE);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    raw=json.loads((a.scan/'RESULTS.json').read_text());receivers={p:SuppliedReceiver(a.tables,p) for p in ('MCS8','MCS10')};classified=[];arrays={};errors=[]
    for row in raw['rows']:
        if not row['accepted']:continue
        i=row['window'];data=np.load(a.scan/f'burst-{i:03d}.npy',allow_pickle=False);order=row['modulation']['order'];profile={16:'MCS8',64:'MCS10'}.get(order)
        if profile is None:errors.append({'window':i,'reason':'unsupported modulation','order':order});continue
        fch=receivers[profile].fch(data);marker=row['marker_unqualified'];recognised={'00110':'MCS8','11001':'MCS10'}.get(marker)
        trusted=bool(row['marker_magnitude_pass'] and sum(x['replica_disagreements'] for x in fch)<=32 and recognised)
        if trusted and recognised!=profile:errors.append({'window':i,'reason':'trusted FCH marker disagrees with QAM classification'});continue
        arrays[i]=data;classified.append({'window':i,'profile':profile,'fch':fch,'marker_trusted':trusted,'marker':marker})
    calibrations={}
    for profile,r in receivers.items():
        selected=[x['window'] for x in classified if x['profile']==profile]
        try:calibrations[profile]=r.calibrate(np.asarray([arrays[i] for i in selected]))
        except ValueError as e:calibrations[profile]={'calibration_pass':False,'error':str(e),'partial':r.report}
        if r.qualified:
            np.save(a.out/f'{profile}-physical-sign-flips.npy',r.bundle.flips)
            calibrations[profile]['selected_window_order']=selected[:48 if profile=='MCS8' else 24]
    ledger=VideoLedger();bywindow={x['window']:x for x in classified}
    for row in raw['rows']:
        i=row['window']
        if i not in bywindow:ledger.gap({'window':i},'frontend/profile rejection');continue
        profile=bywindow[i]['profile'];r=receivers[profile]
        if not r.qualified:ledger.gap({'window':i},'profile calibration failed');continue
        for h in (0,1):
            try:result=r.bundle.decode_bank(arrays[i][2+12*h:14+12*h],h)
            except ValueError as e:ledger.gap({'window':i,'half':h},str(e));continue
            ledger.add({'window':i,'half':h,'profile':profile},result)
    (a.out/'port4-video.bin').write_bytes(ledger.video)
    # Reference/example codec headers are never emitted as received bytes.
    result={'status':'COMPLETE','tables_sha256':hashlib.sha256(table_bytes(a.tables)).hexdigest(),'scan_results_sha256':hashlib.sha256((a.scan/'RESULTS.json').read_bytes()).hexdigest(),'frontend_bursts':raw['accepted_frontend'],'profile_bursts':classified,'rejections':errors,'calibrations':calibrations,'valid_banks':ledger.valid,'port4_bytes':len(ledger.video),'gap_events':sum(x['type']=='gap' for x in ledger.events),'video_codec_decode_verified':False,'codec_configuration_provenance':'Only actually received codec state may be used; reference headers are not emitted','calibration_scope':'Report distinguishes calibration/heldout/test; all accepted output banks listed, not all independent validation.'}
    (a.out/'RESULTS.json').write_text(json.dumps(result,indent=2)+'\n');(a.out/'GAP-LEDGER.json').write_text(json.dumps(ledger.events,indent=2)+'\n');print(json.dumps({k:result[k] for k in ('status','frontend_bursts','valid_banks','port4_bytes','gap_events')},indent=2))
    if ledger.valid==0:raise ValueError('no validated banks; inspect calibration and rejection reports')
if __name__=='__main__':main()
