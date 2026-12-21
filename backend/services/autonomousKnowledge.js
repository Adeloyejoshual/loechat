const SENSITIVE = /(?:[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|\b(?:\+?\d[\d .()-]{7,}\d)\b|\b(?:password|api[_ -]?key|secret)\s*[:=])/i;
const STOP = new Set(["about","after","again","also","been","being","could","does","from","have","into","just","more","most","other","some","than","that","them","there","these","they","this","those","what","when","where","which","with","would","your"]);
export function chunkDocument(text,{maxChars=6000,overlap=300}={}) {
  if(typeof text!=="string"||!Number.isInteger(maxChars)||maxChars<256||!Number.isInteger(overlap)||overlap<0||overlap>=maxChars) throw new TypeError("Invalid document or chunk limits.");
  const source=text.replace(/\r\n?/g,"\n"); const chunks=[];
  let start=0;
  while(start<source.length){let end=Math.min(start+maxChars,source.length);if(end<source.length){const boundary=source.lastIndexOf("\n\n",end);if(boundary>start+Math.floor(maxChars*0.55))end=boundary;else{const sentence=source.lastIndexOf(". ",end);if(sentence>start+Math.floor(maxChars*0.7))end=sentence+1;}}const body=source.slice(start,end).trim();if(body)chunks.push({index:chunks.length,text:body,start,end});if(end>=source.length)break;start=Math.max(start+1,end-overlap);}
  return chunks;
}
export function contentTokens(text){return [...new Set((String(text).toLowerCase().match(/[a-z0-9]{3,}/g)||[]).filter(x=>!STOP.has(x)))];}
export function similarity(a,b){const left=new Set(contentTokens(a)),right=new Set(contentTokens(b));if(!left.size||!right.size)return 0;let common=0;for(const token of left)if(right.has(token))common++;return common/(left.size+right.size-common);}
export function validateEvidenceCandidate({title,content,summary,evidence=[]}) {
  const reasons=[];
  if(typeof title!=="string"||title.trim().length<4||title.length>300)reasons.push("invalid_title");
  if(typeof content!=="string"||content.trim().length<40||content.length>30000)reasons.push("content_length");
  if(typeof summary!=="string"||summary.trim().length<20||summary.length>4000)reasons.push("summary_length");
  if([title,content,summary].some(v=>typeof v==="string"&&SENSITIVE.test(v)))reasons.push("sensitive_data");
  if(!Array.isArray(evidence)||evidence.length>10)reasons.push("invalid_evidence");
  const domains=new Set((evidence||[]).map(e=>String(e.domain||"").toLowerCase()).filter(Boolean));
  if(domains.size<2)reasons.push("insufficient_independent_sources");
  const snippets=(evidence||[]).map(e=>e.content||"").filter(Boolean);
  if(snippets.length>=2&&snippets.some(s=>similarity(summary,s)<0.18))reasons.push("weak_corroboration");
  return {eligible:reasons.length===0,reasons};
}
