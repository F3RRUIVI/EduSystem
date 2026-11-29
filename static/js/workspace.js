(function(){
 document.querySelectorAll('[data-quick-tab]').forEach(button=>button.addEventListener('click',()=>{
  const tab=button.dataset.quickTab;
  const link=Array.from(document.querySelectorAll('.nav-links a')).find(a=>(a.getAttribute('onclick')||'').includes("switchTab('"+tab+"'"));
  if(link)link.click();
 }));
 const nav=document.querySelector('.nav-links');
 if(nav){const observer=new MutationObserver(()=>nav.querySelectorAll('a').forEach(a=>{if(a.classList.contains('active'))a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}));observer.observe(nav,{subtree:true,attributes:true,attributeFilter:['class']});nav.querySelector('.active')?.setAttribute('aria-current','page');}
})();
