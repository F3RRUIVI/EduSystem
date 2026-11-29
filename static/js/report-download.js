window.downloadAcademicReport = async function(path, filename) {
 const r = await fetch(path,{headers:{Authorization:'Bearer '+sessionStorage.getItem('token')}});
 if(r.status===401){sessionStorage.clear();location.href='/';throw Error('401');}
 if(!r.ok)throw Error(String(r.status));
 const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
