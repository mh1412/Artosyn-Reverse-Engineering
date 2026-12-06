#!/usr/bin/env python3
"""Offline receiver implementing independently supplied AR8030 demodulation research.
No inferred gather map, graph, syndrome or byte mask defaults are supplied.
"""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
from fractions import Fraction
import numpy as np
from scipy.signal import resample_poly, savgol_filter

N, C, L = 2048, 128, 2176
K = np.r_[np.arange(-864, 0), np.arange(1, 865)]
PROFILE = {
    'MCS8': dict(qam=16, checks=576, info=1728, words=32, words_per_group=8,
                 group_order=[2,3,0,1], capacity=6884,
                 residues=[[0xCC17,0xB48C,0x2364,0x75C5]]*2),
    'MCS10': dict(qam=64, checks=768, info=1536, words=48, words_per_group=4,
                  group_order=[7,8,9,10,11,0,1,2,3,4,5,6], capacity=9132,
                  residues=[[0xA097,0x5CA5,0x24D4,0x8D7A,0x1AC1,0x3C5F,
                             0xA0DB,0xAF2A,0xC04A,0xA8D2,0x350E,0xCFD8],
                            [0x6D77,0x8D99,0x2284,0x4A3C,0x1575,0x6ACC,
                             0xEC20,0x7832,0xA5B6,0x222F,0x6477,0x3C4B]])}

def bits(a, shape=None):
    a=np.asarray(a)
    if a.dtype.kind not in 'biu' or np.any((a!=0)&(a!=1)) or (shape is not None and a.shape!=shape):
        raise ValueError('invalid binary array/shape')
    return a.astype(np.uint8)

def sequence(seed, lags, count=2047):
    a=list(map(int,seed))
    if len(a)!=11 or set(a)-{0,1} or count<11: raise ValueError('sequence arguments')
    for i in range(11,count): a.append(sum(a[i-j] for j in lags)%2)
    return np.asarray(a,np.uint8)

P=sequence('01011011110',(2,3,10,11))
A=sequence('11101101110',(9,11))

def layout(j):
    if not 0<=j<26: raise ValueError('row outside 0..25')
    p=j//2
    reserved=K%9==(8+3*p)%9
    if j%2==0: phi=1903+(1364*p)//3; parity=int(p%3!=2)
    else: phi=1903+(1364*(p-1))//3-int(p%3==1); parity=int(p%3==2)
    rk=K[reserved]; strong=rk%2==parity
    sign=2*P[(phi+np.arange(len(rk)))%2047].astype(int)-1
    return dict(reserved=reserved, strong_k=rk[strong], sign=sign[strong], data_k=K[~reserved])

def crc16(data):
    s=0
    for b in data:
        s^=int(b)<<8
        for _ in range(8): s=((s<<1)^(0x1021 if s&0x8000 else 0))&65535
    return s

def ap_checksum(data):
    s=0
    for b in data:
        x=s^int(b)
        s=0
        if x<248:
            for i,w in enumerate([4,8,16,32,35,37,41,49]):
                if x>>i&1:s^=w
    return s

def gray_demap(values, order):
    """Research convention: I then Q, MSB first. Positive max-log LLR means bit0."""
    v=np.asarray(values,complex)
    if not np.all(np.isfinite(v)): raise ValueError('nonfinite constellation')
    if order not in (4,16,64,256): raise ValueError('square QAM required')
    m=math.isqrt(order); b=m.bit_length()-1
    levels=(2*np.arange(m)+1-m)/math.sqrt(2*(m*m-1)/3)
    gray=np.arange(m)^(np.arange(m)>>1)
    labels=((gray[:,None]>>np.arange(b-1,-1,-1))&1).astype(np.uint8)
    outs=[]; scores=[]; weaknesses=[]; errors=[]
    for a in (v.real,v.imag):
        distance=(a[...,None]-levels)**2; index=distance.argmin(axis=-1)
        outs.append(labels[index]); errors.append(distance.min(axis=-1))
        llr=np.stack([distance[...,labels[:,i]==1].min(axis=-1)-distance[...,labels[:,i]==0].min(axis=-1) for i in range(b)],axis=-1)
        scores.append(llr)
        if order==16:
            weak=np.min(abs(a[...,None]-(levels[:-1]+levels[1:])/2),axis=-1)<.16
            weaknesses.append(np.repeat(weak[...,None],b,axis=-1))
        else: weaknesses.append(abs(llr)<.035)
    return dict(bits=np.concatenate(outs,axis=-1),llr=np.concatenate(scores,axis=-1),
                weak=np.concatenate(weaknesses,axis=-1),evm=float(np.sqrt(np.mean(errors[0]+errors[1]))))

def classify(values):
    v=np.asarray(values,complex)
    candidates={1:float(np.sqrt(np.mean((abs(v.real)-1)**2+v.imag**2)))}
    candidates.update({m:gray_demap(v,m)['evm'] for m in (4,16,64,256)})
    # Supplied section8: minimize EVM * sqrt(QAM order), not raw EVM.
    scores={k:v*math.sqrt(2 if k==1 else k) for k,v in candidates.items()}
    best=min(scores,key=scores.get)
    return dict(order=2 if best==1 else best,evm=candidates[best],all_evm={str(2 if k==1 else k):x for k,x in candidates.items()},classification_scores={str(2 if k==1 else k):x for k,x in scores.items()})

def fch_rows(data, replica_map):
    """Extract coded192-bit rows only. Does not decode native FCH information/FEC."""
    data=np.asarray(data,complex)
    r=np.asarray(replica_map)
    if data.shape!=(2,1536) or r.dtype.kind not in 'iu' or r.shape!=(192,8) or not np.array_equal(np.sort(r.ravel()),np.arange(1536)):
        raise ValueError('two rows and complete 192x8 replica bijection required')
    out=[]
    for j in range(2):
        whiten=A[(894+j+864-layout(j)['data_k'])%2047]
        values=data[j].real*(1-2*whiten.astype(int)); gathered=values[r]
        hard=gathered.sum(axis=1)<0
        out.append(dict(coded_row_hex=np.packbits(hard,bitorder='big').tobytes().hex(),
                        replica_disagreements=int(np.sum((gathered<0)!=hard[:,None]))))
    return out

def cp_acquire(y, fs, a0=0, b0=None):
    y=np.asarray(y,complex); b0=len(y) if b0 is None else int(b0)
    if fs<=0 or a0<0 or b0>len(y) or a0>=b0: raise ValueError('bounds/rate')
    lo=a0+math.ceil(350e-6*fs); hi=b0-N-C+1
    if hi<=lo: raise ValueError('insufficient CP search samples')
    z=y[lo:b0]; prod=z[:-N]*z[N:].conj()
    def running(v):
        t=np.r_[0,np.cumsum(v)];return t[C:]-t[:-C]
    corr=running(prod); e1=running(abs(z[:-N])**2);e2=running(abs(z[N:])**2)
    score=abs(corr)/np.maximum(np.sqrt(e1*e2),1e-30)
    slot=(np.arange(len(score))+lo-a0)%L
    count=np.bincount(slot,minlength=L); sums=np.bincount(slot,weights=score,minlength=L)
    means=np.divide(sums,count,out=np.zeros(L),where=count>0); o=int(means.argmax())
    if means[o]<=.86: raise ValueError('CP coherence below .86')
    f=-np.angle(corr[slot==o].sum())*fs/(2*np.pi*N)
    h=a0+o+math.ceil((2.9*N-o)/L)*L
    return dict(h0=h,slot=o,cp_score=float(means[o]),cfo_fractional_hz=float(f),fold_count=int(count[o]))

def equalize_trial(y, fs, h, f):
    if h-2*N<0 or h+C+25*L+N>len(y): raise ValueError('incomplete training/26 rows')
    def fft_at(t):
        idx=np.arange(t,t+N)
        return np.fft.fft(y[idx]*np.exp(-2j*np.pi*f*(idx-h)/fs))
    w=(fft_at(h-2*N)+fft_at(h-N))/2
    even=K[K%2==0]; wt=w[even%N]
    amp=savgol_filter(abs(wt)/np.sqrt(2),51,2,mode='interp')
    phase=savgol_filter(np.unwrap(np.angle(wt**2))/2,51,2,mode='interp')
    channel=np.exp(-1j*np.interp(K,even,phase))/np.maximum(np.interp(K,even,amp),1e-9)
    out=[]; coherences=[]
    for j in range(26):
        lay=layout(j); eq=fft_at(h+C+j*L)[K%N]*channel
        pilot_idx=np.searchsorted(K,lay['strong_k']); v=eq[pilot_idx]*lay['sign']
        coeff=np.linalg.lstsq(np.c_[np.ones(len(v)),lay['strong_k']],np.unwrap(np.angle(v)),rcond=None)[0]
        eq*=np.exp(-1j*(coeff[0]+coeff[1]*K)); v=eq[pilot_idx]*lay['sign']
        coherence=abs(v.sum())/max(abs(v).sum(),1e-15)
        scale=max(v.sum().real/96,.08*abs(v).sum()/96,1e-15)
        out.append(eq[~lay['reserved']]/scale);coherences.append(float(coherence))
    out=np.asarray(out); modulation=classify(out[2:])
    return dict(h=h,cfo_hz=f,data=out,coherences=coherences,modulation=modulation,
                score=min(coherences)+float(np.median(coherences)))

def frontend(y, fs, a0=0, b0=None):
    cp=cp_acquire(y,fs,a0,b0); candidates=[]; best=None
    for q in (0,-1,1):
        for b in (0,1,-1,2,-2,3,-3,4,-4,5,-5):
            h=cp['h0']+q*L; f=cp['cfo_fractional_hz']+b*fs/N
            if h-2*N<a0 or (b0 is not None and h+C+25*L+N>b0):continue
            try:r=equalize_trial(y,fs,h,f)
            except ValueError:continue
            candidates.append({k:v for k,v in r.items() if k!='data'})
            if best is None or r['score']>best['score']:best=r
            if min(r['coherences'])>.94:break
        if best is not None and min(best['coherences'])>.94:break
    if best is None:raise ValueError('no complete acquisition trial')
    best['accepted']=min(best['coherences'])>.90 and best['modulation']['evm']<.19
    # Marker cannot be trusted without absent FCH replica map/disagreement count.
    marker=best['data'][0,[782,805,816,993,1107]]
    best['marker_unqualified']=''.join(str(int(x)) for x in marker.real<0)
    best['marker_magnitude_pass']=bool(np.all(abs(marker)>=.35))
    best['cp']=cp;best['trials']=candidates
    return best

class AffineCode:
    def __init__(self, rows, n):
        self.n=int(n);self.rows=[]
        for row in rows:
            r=np.asarray(row)
            if r.dtype.kind not in 'iu' or r.ndim!=1 or len(r)<2 or np.any(r<0) or np.any(r>=n) or len(np.unique(r))!=len(r):raise ValueError('invalid sparse parity row')
            self.rows.append(r.astype(int))
        if not self.rows:raise ValueError('empty parity graph')
        self.variable=np.concatenate(self.rows);self.check=np.repeat(np.arange(len(rows)),[len(x) for x in self.rows])
    def syndrome(self, word):
        word=bits(word,(self.n,));return (np.bincount(self.check,weights=word[self.variable],minlength=len(self.rows)).astype(int)%2).astype(np.uint8)
    def decode(self, llr, target, iterations=25):
        llr=np.asarray(llr,float);target=bits(target,(len(self.rows),))
        if llr.shape!=(self.n,) or not np.all(np.isfinite(llr)) or iterations<0:raise ValueError('invalid LLR/iterations')
        q=llr[self.variable].copy();posterior=llr.copy()
        for iteration in range(iterations+1):
            hard=(posterior<0).astype(np.uint8); failures=int(np.count_nonzero(self.syndrome(hard)^target))
            if failures==0:return dict(bits=hard,valid=True,iterations=iteration,failed_checks=0)
            if iteration==iterations:break
            mag=abs(q); min1=np.full(len(self.rows),np.inf);np.minimum.at(min1,self.check,mag)
            count=np.bincount(self.check,weights=mag==min1[self.check],minlength=len(self.rows))
            min2=np.full(len(self.rows),np.inf);np.minimum.at(min2,self.check,np.where(mag>min1[self.check],mag,np.inf))
            minimum=np.where((mag==min1[self.check])&(count[self.check]==1),min2[self.check],min1[self.check])
            neg=(q<0).astype(np.uint8)
            parity=np.bincount(self.check,weights=neg,minlength=len(self.rows)).astype(int)%2
            sign=1-2*(parity[self.check]^target[self.check]^neg).astype(int)
            message=.8*sign*minimum
            posterior=llr+np.bincount(self.variable,weights=message,minlength=self.n)
            q=np.clip(posterior[self.variable]-message,-40,40)
        return dict(bits=hard,valid=False,iterations=iterations,failed_checks=failures)

def solve_gf2(matrix, rhs):
    """Exact elimination; return one particular solution plus nullspace, not a guessed mask."""
    m=bits(matrix);b=bits(rhs,(m.shape[0],));m=m.copy();b=b.copy();pivots=[];row=0
    for col in range(m.shape[1]):
        found=np.flatnonzero(m[row:,col])
        if not len(found):continue
        i=row+int(found[0]);m[[row,i]]=m[[i,row]];b[[row,i]]=b[[i,row]]
        others=np.flatnonzero(m[:,col]);others=others[others!=row]
        m[others]^=m[row];b[others]^=b[row];pivots.append(col);row+=1
        if row==len(m):break
    if np.any(b[~m.any(axis=1)]):raise ValueError('inconsistent GF2 system')
    solution=np.zeros(m.shape[1],np.uint8);solution[pivots]=b[:len(pivots)]
    null=[]
    for col in sorted(set(range(m.shape[1]))-set(pivots)):
        v=np.zeros(m.shape[1],np.uint8);v[col]=1;v[pivots]=m[:len(pivots),col];null.append(v)
    return solution,null,pivots

def serialize(word, profile):
    p=PROFILE[profile];word=bits(word,(2304,));i=np.arange(p['info'])
    idx=96*(i//96)+((55-i%96)%96 if profile=='MCS8' else (1+i%96)%96)
    return np.packbits(word[idx],bitorder='big').tobytes()

def parse_mac(data):
    data=bytes(data)
    if len(data)<16 or data[:2]!=b'\x58\x00':raise ValueError('MAC size/magic')
    count=data[7]
    if count not in (0,1) or data[6]!=6:raise ValueError('unsupported MAC form')
    hlen=8+4*count;header=bytearray(data[:hlen]);stored=int.from_bytes(header[2:4],'little');header[2:4]=b'\x00\x00'
    if crc16(header)!=stored:raise ValueError('MAC header CRC')
    ap=data[hlen:hlen+6]
    if ap[1]!=data[4] or ap_checksum(ap[1:])!=ap[0]:raise ValueError('AP sequence/checksum')
    if data[hlen+6:hlen+8]!=b'\x00\x00':raise ValueError('MAC alignment')
    descriptor=int.from_bytes(data[8:12],'little') if count else 0
    size=descriptor>>12
    if len(data)!=(hlen+8+size if count else 16):raise ValueError('MAC payload length')
    return dict(sequence=data[4],private=data[5],descriptor_count=count,port=descriptor&255 if count else None,
                flags=(descriptor>>8)&15 if count else None,payload=data[hlen+8:] if count else b'',mac_checks_pass=True)

def reconstruct(words, profile, half, mask):
    """Call only after each word's parity gate. Enforce transport residues before XOR."""
    p=PROFILE[profile]
    if half not in (0,1) or len(words)!=p['words']:raise ValueError('profile word count/half')
    native=b''.join(serialize(w,profile) for w in words);mask=bytes(mask)
    if len(mask)!=len(native):raise ValueError('complete absolute mask required')
    group_len=p['words_per_group']*p['info']//8
    for i,start in enumerate(range(0,len(native),group_len)):
        g=native[start:start+group_len]
        if crc16(g[:-2])^int.from_bytes(g[-2:],'big')!=p['residues'][half][i]:raise ValueError('transport affine CRC')
    bank=bytes(a^b for a,b in zip(native,mask));groups=[bank[i:i+group_len] for i in range(0,len(bank),group_len)]
    lengths=[int.from_bytes(g[:2],'big') for g in groups]
    if len(set(lengths))!=1 or not 16<=lengths[0]<=p['capacity']:raise ValueError('group length agreement/range')
    mac=b''.join(groups[i][5:-2] for i in p['group_order'])
    if len(mac)!=p['capacity'] or any(mac[lengths[0]:]):raise ValueError('capacity/nonzero trailing padding')
    result=parse_mac(mac[:lengths[0]]);result['transport_crc_pass']=True;return result

class ProfileBundle:
    """Internal validated profile representation populated from the bundled tables."""
    def __init__(self,obj):
        if obj.get('schema')!='ar8030-research-profile-v1':raise ValueError('bundle schema')
        self.profile=obj['profile'];self.p=PROFILE[self.profile];p=self.p
        self.map=np.asarray(obj['gather_map']);bps=int(math.log2(p['qam']));total=12*1536*bps
        if self.map.dtype.kind not in 'iu' or self.map.shape!=(total,) or not np.array_equal(np.sort(self.map),np.arange(total)):raise ValueError('complete gather bijection required')
        self.code=AffineCode(obj['parity_rows'],2304)
        if len(self.code.rows)!=p['checks']:raise ValueError('parity graph dimensions')
        self.targets=bits(obj['target_syndromes'],(2,p['words'],p['checks']))
        self.flips=bits(obj['physical_tone_flips'],(2,12*1536))
        self.masks=[bytes.fromhex(s) for s in obj['mask_hex']]
        if len(self.masks)!=2 or any(len(m)!=p['words']*p['info']//8 for m in self.masks):raise ValueError('missing bank masks')
    def decode_bank(self, values, half):
        if half not in (0,1):raise ValueError('half')
        values=np.asarray(values,complex)
        if values.shape!=(12,1536):raise ValueError('complete payload bank required')
        values=values.ravel()*(1-2*self.flips[half].astype(int));demap=gray_demap(values,self.p['qam'])
        hard=demap['bits'].ravel()[self.map].reshape(-1,2304);weak=demap['weak'].ravel()[self.map].reshape(-1,2304)
        targets=self.targets[half]
        frac=sum(np.count_nonzero(self.code.syndrome(b)^s) for b,s in zip(hard,targets))/(hard.shape[0]*self.p['checks'])
        if self.profile=='MCS10' and frac>.12:raise ValueError('MCS10 aggregate syndrome gate')
        decoded=[];diagnostics=[]
        for b,w,s in zip(hard,weak,targets):
            for weak_mag in (1,2.5,4):
                r=self.code.decode((1-2*b.astype(int))*np.where(w,weak_mag,10),s)
                if r['valid']:break
            if not r['valid']:raise ValueError('LDPC target syndrome failure')
            decoded.append(r['bits']);diagnostics.append({k:v for k,v in r.items() if k!='bits'})
        result=reconstruct(decoded,self.profile,half,self.masks[half]);result['ldpc']=diagnostics
        return result

def main():
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='mode',required=True)
    f=sub.add_parser('frontend');f.add_argument('input',type=Path);f.add_argument('--sample-rate',type=float,required=True);f.add_argument('--working-rate',type=float,required=True);f.add_argument('--analog-bandwidth',type=float,required=True);f.add_argument('--start',type=int,default=0);f.add_argument('--end',type=int,required=True);f.add_argument('--out',type=Path,required=True)
    b=sub.add_parser('bank');b.add_argument('input',type=Path,help='12x1536 equalized complex NPY');b.add_argument('--bundle',type=Path,required=True);b.add_argument('--half',type=int,choices=[0,1],required=True);b.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    if args.out.exists():raise ValueError('output already exists')
    if args.mode=='frontend':
        required=2*864*args.working_rate/N
        if min(args.sample_rate,args.analog_bandwidth)<required:raise ValueError('recording cannot contain full documented active band; resampling cannot restore it')
        src=np.load(args.input,mmap_mode='r',allow_pickle=False)
        if src.ndim==2 and src.shape[0]==1:src=src[0]
        if src.ndim!=1 or not np.iscomplexobj(src) or not 0<=args.start<args.end<=len(src):raise ValueError('IQ shape/bounds')
        y=np.asarray(src[args.start:args.end]);ratio=Fraction(args.working_rate/args.sample_rate).limit_denominator(10000)
        if abs(float(ratio)-args.working_rate/args.sample_rate)>1e-10:raise ValueError('unsupported resampling ratio')
        y=resample_poly(y,ratio.numerator,ratio.denominator) if ratio!=1 else y
        result=frontend(y,args.working_rate);data=result.pop('data');args.out.mkdir(parents=True)
        np.save(args.out/'equalized.npy',data);result.update(source_start=args.start,source_end=args.end,sample_rate=args.sample_rate,working_rate=args.working_rate,full_decode=False)
        (args.out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    else:
        bundle=ProfileBundle(json.loads(args.bundle.read_text()));result=bundle.decode_bank(np.load(args.input,allow_pickle=False),args.half)
        payload=result.pop('payload');result['payload_hex']=payload.hex();result['profile_bundle_sha256']=hashlib.sha256(args.bundle.read_bytes()).hexdigest()
        args.out.mkdir(parents=True);(args.out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
        if result['port']==4:(args.out/'video-fragment.bin').write_bytes(payload)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
