// Uses the existing GPL-3.0-only source receiver parser by import; original untouched.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {RadioVideo, splitAnnexB, AccessUnits} from './video/video.js';
const [input,out]=process.argv.slice(2);
if (!input || !out || fs.existsSync(out)) throw Error('input decode directory and NEW output required');
fs.mkdirSync(out,{recursive:true});
const data=fs.readFileSync(path.join(input,'port4-video.bin'));
const ledger=JSON.parse(fs.readFileSync(path.join(input,'GAP-LEDGER.json')));
const rows=[],faults=[],frames=[],nals={};let total=0;
const units=new AccessUnits(frame=>frames.push(frame),metadata=>rows.push({type:'codec_format',metadata}));
const stream=[];
const parser=new RadioVideo((payload,metadata)=>{
  const i=rows.filter(r=>r.type==='packet').length;
  fs.writeFileSync(path.join(out,`packet-${String(i).padStart(4,'0')}.bin`),payload);
  const types=splitAnnexB(payload).map(n=>{const t=(n[0]>>1)&63;nals[t]=(nals[t]??0)+1;return t;});
  rows.push({type:'packet',index:i,bytes:payload.length,sha256:crypto.createHash('sha256').update(payload).digest('hex'),metadata,nal_types:types});
  total+=payload.length;stream.push(payload);units.packet(payload,metadata);
},reason=>faults.push(reason),true);
let at=0;const gaps=[...new Set(ledger.filter(e=>e.type==='gap').map(e=>e.video_offset))].sort((a,b)=>a-b);
for(const end of [...gaps,data.length]){
  if(end<at || end>data.length)throw Error('bad gap bounds');
  // Bounded chunks to exercise the actual stream parser.
  for(let i=at;i<end;i+=4096)parser.push(data.subarray(i,Math.min(i+4096,end)));
  parser.reset();units.reset();at=end;
}
fs.writeFileSync(path.join(out,'complete-payloads.hevc'),Buffer.concat(stream));
const result={input_bytes:data.length,radio_packets:rows.filter(r=>r.type==='packet').length,radio_payload_bytes:total,parser_faults:faults,reset_at_gap_offsets:gaps,nal_type_counts:nals,codec_ready_access_units:frames.length,codec_parameter_types:[...units.parameters.keys()],parser_source_sha256:crypto.createHash('sha256').update(fs.readFileSync(new URL('./video/video.js', import.meta.url))).digest('hex'),packets:rows};
fs.writeFileSync(path.join(out,'RESULTS.json'),JSON.stringify(result,null,2)+'\n');
if(frames.length)fs.writeFileSync(path.join(out,'codec-ready.hevc'),Buffer.concat(frames.map(f=>f.data)));
console.log(JSON.stringify({...result,packets:undefined},null,2));
