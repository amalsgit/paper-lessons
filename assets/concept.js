/* Shared rendering for a foundation concept: used by lesson pages and the concept library. */
window.PL=(()=>{
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const md=s=>esc(s).replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>').replace(/(^|[^*])\*([^*\s][^*]*)\*/g,'$1<i>$2</i>');
const paras=a=>(Array.isArray(a)?a:[a]).filter(Boolean).map(p=>`<p>${md(p)}</p>`).join('');
/* the full explanation: basics, mechanism, training, worked example, analogy */
const body=(c,extra)=>{const e=c.example||{};
 return `${paras(c.explain)}
${(c.how_it_works||[]).length?`<h3>How it works, step by step</h3><ol class="steps">${c.how_it_works.map(s=>`<li><b>${md(s.step)}.</b> ${md(s.detail)}</li>`).join('')}</ol>`:''}
${(c.how_trained||[]).length?`<h3>How it’s trained</h3>${paras(c.how_trained)}`:''}
${e.setup||(e.steps||[]).length?`<div class="card example"><h3>Worked example</h3>${e.setup?`<p>${md(e.setup)}</p>`:''}<ol>${(e.steps||[]).map(s=>`<li>${md(s)}</li>`).join('')}</ol>${e.result?`<p style="margin:0"><b>What it shows:</b> ${md(e.result)}</p>`:''}</div>`:''}
${extra||''}
${c.analogy?`<div class="read" style="max-width:760px;margin-top:14px"><b>Analogy.</b> ${md(c.analogy)}</div>`:''}`};
const STATUS={'frozen':'','fine-tuned':'tuned','trained from scratch':'trained'};
const status=s=>`<span class="st ${STATUS[String(s).toLowerCase()]??''}">${esc(s||'not stated')}</span>`;
return {esc,md,paras,body,status};
})();
