/* Общие кнопки главной и страниц сериалов: «Поделиться», «В календарь», установка на телефон */
{
const toast=t=>{const d=document.createElement('div');d.textContent=t;d.setAttribute('role','status');
  d.style.cssText='position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:12px 18px;border-radius:12px;font-weight:700;z-index:50;max-width:90vw';
  document.body.append(d);setTimeout(()=>d.remove(),2500)};
async function share(b){
  const url=new URL(b.dataset.u,document.baseURI).href;
  if(navigator.share){try{await navigator.share({title:b.dataset.share,url});return}catch(e){if(e.name==='AbortError')return}}
  try{await navigator.clipboard.writeText(url);toast('Ссылка скопирована')}catch(e){prompt('Скопируйте ссылку:',url)}
}
function calendar(b){
  const d=document.createElement('dialog');d.setAttribute('aria-label','Добавить в календарь');
  d.style.cssText='border:0;border-radius:16px;padding:18px;width:min(420px,calc(100% - 24px));background:var(--bg);color:var(--ink)';
  const film=b.dataset.film==='1',st='display:block;padding:14px 16px;margin:10px 0;border-radius:12px;background:var(--bg2);color:inherit;text-decoration:none;font-weight:700';
  d.innerHTML=`<h2 style="margin:0 0 6px">В календарь</h2>
<a style="${st}" data-g target="_blank" rel="noopener">Google Календарь<br><small style="font-weight:400">${film?'дата премьеры':'только следующая серия'}</small></a>
<a style="${st}" data-i>Другой календарь<br><small style="font-weight:400">${film?'файл с датой премьеры':'файл со всеми будущими сериями'}, подходит для iPhone</small></a>
<button type="button" style="${st};border:0;width:100%;font:inherit;cursor:pointer">Закрыть</button>`;
  d.querySelector('[data-g]').href=b.dataset.g;d.querySelector('[data-i]').href=b.dataset.cal;
  d.onclick=e=>{if(e.target===d||e.target.closest('a,button'))d.close()};d.onclose=()=>d.remove();
  document.body.append(d);d.showModal();
}
document.addEventListener('click',e=>{
  const s=e.target.closest('[data-share]');if(s)return share(s);
  const c=e.target.closest('[data-cal]');if(c)calendar(c);
});
/* Кнопка появляется, только если браузер сам предлагает установку */
let ask=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();ask=e;const b=document.getElementById('install');if(b)b.hidden=false});
document.getElementById('install')?.addEventListener('click',async e=>{if(!ask)return;e.target.hidden=true;await ask.prompt();ask=null});
}
