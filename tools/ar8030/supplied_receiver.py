"""Adapter/calibration for supplied decoder tables.
Research calibration may be connection-specific. No training label or video bytes required.
"""
import hashlib,json,math
from collections import Counter
from pathlib import Path
import numpy as np
import research_decoder as d
from artifact_io import table_bytes

class SuppliedReceiver:
    def __init__(self,path,profile):
        self.path=Path(path);raw=table_bytes(self.path);self.sha=hashlib.sha256(raw).hexdigest();self.tables=json.loads(raw)
        self.name=profile;self.p=d.PROFILE[profile];r=self.tables[profile.lower()];self.r=r
        halves=[r,r] if profile=='MCS8' else r['half'];self.bps=int(np.log2(self.p['qam']))
        n=np.arange(self.p['info']);expected=96*(n//96)+((55-n%96)%96 if profile=='MCS8' else (1+n%96)%96)
        if r['systematic_order']!=expected.tolist() or r['group_order']!=self.p['group_order']:raise ValueError('serialization mismatch')
        for h,part in enumerate(halves):
            if part['crc']!=self.p['residues'][h]:raise ValueError('CRC residues mismatch')
        self.obj={'schema':'ar8030-research-profile-v1','profile':profile,'gather_map':r['map'],
                  'parity_rows':r['graph']['rows'],'target_syndromes':[np.asarray(h['syndrome']).reshape(self.p['words'],self.p['checks']).tolist() for h in halves],
                  'physical_tone_flips':np.zeros((2,12*1536),np.uint8).tolist(),'mask_hex':[h['mask_hex'] for h in halves]}
        self.bundle=d.ProfileBundle(self.obj);self.mapping=self.bundle.map.reshape(-1,2304)
        self.transforms=[]
        for pn in r['pn']:
            raw=bytes.fromhex(pn['transform_hex']);size=pn['bytes_per_row']
            if len(raw)!=pn['rows']*size:raise ValueError('transform length')
            self.transforms.append([int.from_bytes(raw[j:j+size],'little') for j in range(0,len(raw),size)])
        self.qualified=False;self.report=None

    def words(self, bank, half, correct=False):
        data=np.asarray(bank,complex)
        if data.shape!=(12,1536):raise ValueError('bank shape')
        if correct:data=data.ravel()*(1-2*self.bundle.flips[half].astype(int))
        dm=d.gray_demap(data,self.p['qam']);hard=dm['bits'].ravel()[self.bundle.map].reshape(-1,2304);weak=dm['weak'].ravel()[self.bundle.map].reshape(-1,2304)
        return hard,weak

    def provisional(self,bank,half):
        hard,weak=self.words(bank,half,True);words=[]
        for b,w,s in zip(hard,weak,self.bundle.targets[half]):
            for mag in (1,2.5,4):
                result=self.bundle.code.decode((1-2*b.astype(int))*np.where(w,mag,10),s)
                if result['valid']:break
            if not result['valid']:raise ValueError('calibration LDPC failure')
            words.append(result['bits'])
        return b''.join(d.serialize(w,self.name) for w in words)

    def calibrate(self,bursts):
        self.qualified=False;self.bundle.flips[:]=0
        bursts=np.asarray(bursts,complex)
        if bursts.ndim!=3 or bursts.shape[1:]!=(26,1536):raise ValueError('full26-row bursts required')
        limit=48 if self.name=='MCS8' else 24;bursts=bursts[:limit]
        if len(bursts)<6:raise ValueError('at least six calibration bursts required')
        synd=[]
        for burst in bursts:
            halves=[]
            for h in (0,1):
                hard,_=self.words(burst[2+12*h:14+12*h],h)
                halves.append([self.bundle.code.syndrome(b) for b in hard])
            synd.append(halves)
        synd=np.asarray(synd,np.uint8);flat=synd.reshape(len(synd),-1)
        neighborhoods=[np.flatnonzero(np.mean(flat!=row,axis=1)<.055).tolist() for row in flat]
        chosen=max(neighborhoods,key=len)
        if len(chosen)<6:raise ValueError('no stable syndrome neighborhood of six')
        held=chosen[::4];train=[i for j,i in enumerate(chosen) if j%4]
        sums=synd[train].sum(axis=0)
        if np.any(sums*2==len(train)):raise ValueError('syndrome majority tied')
        majority=(sums*2>len(train)).astype(np.uint8)
        for h in (0,1):
            for w,pn in enumerate(self.r['pn']):
                rhs=majority[h,w]^self.bundle.targets[h,w]
                rhs_int=int.from_bytes(np.packbits(rhs,bitorder='little').tobytes(),'little')
                transformed=np.array([(r&rhs_int).bit_count()%2 for r in self.transforms[w]],np.uint8)
                if self.name=='MCS8':
                    if transformed[-1]:raise ValueError('inconsistent MCS8 PN parity')
                    x=np.zeros(576,np.uint8);x[pn['pivots']]=transformed[:-1]
                else:x=transformed
                self.bundle.flips[h,pn['tones']]=x
        choices=[]
        if self.name=='MCS8':
            group_len=self.p['words_per_group']*self.p['info']//8
            for h in (0,1):
                residuals=[[] for _ in self.p['group_order']]
                for i in train:
                    try:native=self.provisional(bursts[i,2+12*h:14+12*h],h)
                    except ValueError:continue
                    for g,start in enumerate(range(0,len(native),group_len)):
                        part=native[start:start+group_len];residuals[g].append(d.crc16(part[:-2])^int.from_bytes(part[-2:],'big'))
                for g,values in enumerate(residuals):
                    if not values:raise ValueError('no training CRC residuals')
                    value,count=Counter(values).most_common(1)[0]
                    if count<max(2,math.ceil(len(train)/2)):raise ValueError('insufficient training CRC vote')
                    delta=value^self.p['residues'][h][g];matches=[]
                    for subset in range(256):
                        effect=0
                        for w in range(8):
                            if subset>>w&1:effect^=self.r['crc_null_effect'][8*g+w]
                        if effect==delta:matches.append(subset)
                    if len(matches)!=1:raise ValueError('CRC null direction unresolved/ambiguous')
                    selected=matches[0];choices.append({'half':h,'group':g,'subset':selected,'support':count})
                    for w in range(8):
                        if selected>>w&1:
                            pn=self.r['pn'][8*g+w];self.bundle.flips[h,pn['tones']]^=d.bits(pn['null'])
        validation=[]
        for i in held:
            for h in (0,1):
                try:
                    result=self.bundle.decode_bank(bursts[i,2+12*h:14+12*h],h)
                    validation.append({'burst':i,'half':h,'valid':True,'sequence':result['sequence'],'port':result['port']})
                except ValueError as e:validation.append({'burst':i,'half':h,'valid':False,'error':str(e)})
        successes=sum(x['valid'] for x in validation);required=max(4,math.ceil(.75*len(validation)))
        self.report={'profile':self.name,'tables_sha256':self.sha,'calibration_observations':len(bursts),'neighborhood':chosen,'training_indices':train,'heldout_indices':held,'crc_null_choices':choices,'heldout':validation,'required_valid_banks':required,'valid_banks':successes,'calibration_pass':successes>=required,'scope':'Fixed supplied tables and masks; local sign calibration, not qualified cross-connection transfer'}
        self.qualified=successes>=required
        if not self.qualified:raise ValueError('held-out complete MAC/transport calibration gate failed')
        return self.report

    def decode(self,burst):
        if not self.qualified:raise ValueError('uncalibrated receiver')
        return [self.bundle.decode_bank(burst[2+12*h:14+12*h],h) for h in (0,1)]

    def fch(self,data):
        pp=self.tables['pilots'];return d.fch_rows(data[:2],np.array(pp['fch_replica_map']).reshape(pp['replica_shape']))
