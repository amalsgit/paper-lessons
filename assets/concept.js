/* Shared rendering for a foundation concept: used by lesson pages and the concept library. */
window.PL=(()=>{
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* math: $...$ inline, $$...$$ display, rendered by KaTeX when it has loaded; plain text otherwise */
const tex=(t,d)=>{try{if(window.katex)return katex.renderToString(t,{displayMode:d,throwOnError:false})}catch(e){}return `<span class="tex">${esc(t)}</span>`};
const MATH=/\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$([^\s$](?:[^$\n]*?[^\s$\\])?)\$(?!\d)/g;
const fmt=s=>s.replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>').replace(/(^|[^*])\*([^*\s][^*]*)\*/g,'$1<i>$2</i>');
const md=s=>{const m=[];const t=String(s??'').replace(MATH,(x,a,b,c,d)=>{m.push(a!=null||b!=null?tex(a??b,true):tex(c??d,false));return `\u0000${m.length-1}\u0000`});
 return fmt(esc(t)).replace(/\u0000(\d+)\u0000/g,(x,i)=>m[i])};
const paras=a=>(Array.isArray(a)?a:[a]).filter(Boolean).map(p=>`<p>${md(p)}</p>`).join('');
/* the full explanation: basics, mechanism, training, worked example, analogy */
const body=(c,extra)=>{const e=c.example||{};
 return `${paras(c.explain)}
${(c.how_it_works||[]).length?`<h3>How it works, step by step</h3><ol class="steps">${c.how_it_works.map(s=>typeof s==='string'?`<li>${md(s)}</li>`:`<li>${s.step?`<b>${md(s.step)}.</b> `:''}${md(s.detail)}</li>`).join('')}</ol>`:''}
${(c.how_trained||[]).length?`<h3>How it’s trained</h3>${paras(c.how_trained)}`:''}
${e.setup||(e.steps||[]).length?`<div class="card example"><h3>Worked example</h3>${e.setup?`<p>${md(e.setup)}</p>`:''}<ol>${(e.steps||[]).map(s=>`<li>${md(s)}</li>`).join('')}</ol>${e.result?`<p style="margin:0"><b>What it shows:</b> ${md(e.result)}</p>`:''}</div>`:''}
${extra||''}
${c.analogy?`<div class="read" style="max-width:760px;margin-top:14px"><b>Analogy.</b> ${md(c.analogy)}</div>`:''}`};
/* videos to watch: real YouTube picks, plus a search link so there is always somewhere to go */
const videos=(list,query,label)=>{const v=(list||[]).filter(x=>x&&/^[\w-]{6,20}$/.test(x.id||''));
 const search=query?`<a class="yt-more" href="https://www.youtube.com/results?search_query=${encodeURIComponent(query)}" target="_blank" rel="noopener">Search YouTube for more ↗</a>`:'';
 if(!v.length&&!search)return '';
 return `<div class="yt"><p class="kicker" style="margin:0 0 8px">${esc(label||'Watch to learn more')}</p>${v.length?`<div class="yt-list">${v.map(x=>`<a class="yt-card" href="https://www.youtube.com/watch?v=${x.id}" target="_blank" rel="noopener"><span class="yt-thumb"><img src="https://i.ytimg.com/vi/${x.id}/mqdefault.jpg" alt="" loading="lazy" width="320" height="180">${x.length?`<span class="yt-len">${esc(x.length)}</span>`:''}</span><span class="yt-text"><b>${esc(x.title)}</b><span class="meta">${esc(x.channel)}</span>${x.why?`<span class="yt-why">${md(x.why)}</span>`:''}</span></a>`).join('')}</div>`:''}${search}</div>`};
const STATUS={'frozen':'','fine-tuned':'tuned','trained from scratch':'trained'};
const status=s=>`<span class="st ${STATUS[String(s).toLowerCase()]??''}">${esc(s||'not stated')}</span>`;
return {esc,md,paras,body,status,videos};
})();
