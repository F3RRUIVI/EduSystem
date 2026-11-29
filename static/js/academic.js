/* Academic admin UI: all user-provided text is rendered as text nodes. */
let academicData = {groups:[],subjects:[]}, academicUsers=[], semesterEdit=null;
const el=id=>document.getElementById(id);
async function academicRequest(url,method='GET',data){
 const r=await authFetch(url,{method,headers:{'Content-Type':'application/json'},...(data===undefined?{}:{body:JSON.stringify(data)})});
 const result=await r.json(); if(!r.ok) throw Error(typeof result.detail==='string'?result.detail:eduT('Проверьте введённые данные')); return result;
}
function options(id,rows,value='name',label='name'){
 const select=el(id); select.replaceChildren(new Option(eduT('Выберите…'),''));
 rows.forEach(r=>select.add(new Option(r[label],r[value])));
}
async function refreshCatalogOptions(){
 academicData=await academicRequest('/api/academic/catalogs');
 ['newGroup','academicGroup'].forEach(id=>options(id,academicData.groups));
 ['newSubject','academicSubject','academicEnrollSubject'].forEach(id=>options(id,academicData.subjects));
}
function node(tag,text){const n=document.createElement(tag); if(text!==undefined)n.textContent=text;return n;}
function action(label,fn){const b=node('button',label);b.type='button';b.className='btn-action';b.onclick=()=>runAcademic(fn);return b;}
async function runAcademic(fn){try{await fn();}catch(e){showToast(e.message,'error');}}
function table(headers,rows){const wrapper=node('div');wrapper.className='table-responsive';const t=node('table'),head=node('thead'),tr=node('tr');headers.forEach(h=>tr.append(node('th',h)));head.append(tr);t.append(head);const body=node('tbody');rows.forEach(row=>{const line=node('tr');row.forEach(v=>{const c=node('td');if(v instanceof Node)c.append(v);else c.textContent=v;line.append(c);});body.append(line);});t.append(body);wrapper.append(t);return wrapper;}
function renderCatalog(kind,title){const panel=node('div');panel.append(node('h4',title));const f=node('form');f.className='academic-form';const input=node('input');input.required=true;input.maxLength=100;input.placeholder=eduT('Название');const add=node('button',eduT('Добавить'));add.className='btn-action';f.append(input,add);f.onsubmit=e=>{e.preventDefault();runAcademic(async()=>{await academicRequest('/api/academic/catalogs/'+kind,'POST',{name:input.value});await loadAcademic();});};panel.append(f);panel.append(table([eduT('Название'),eduT('Действия')],academicData[kind].map(r=>{const buttons=node('div');buttons.className='academic-form';buttons.append(action(eduT('Изменить'),async()=>{const name=prompt(eduT('Новое название'),r.name);if(name===null)return;await academicRequest(`/api/academic/catalogs/${kind}/${r.id}`,'PATCH',{name});await loadAcademic();loadDashboardData();}),action(eduT('Удалить'),async()=>{if(!confirm(eduT('Удалить запись?')))return;await academicRequest(`/api/academic/catalogs/${kind}/${r.id}`,'DELETE');await loadAcademic();}));return [r.name,buttons];})));return panel;}
function fillAcademicUser(){const u=academicUsers.find(r=>String(r.id)===el('academicUser').value);el('academicName').value=u?.full_name||'';el('academicGroup').hidden=u?.role!=='student';el('academicSubject').hidden=u?.role!=='teacher';el('academicGroup').value=u?.group_name||'';el('academicSubject').value=u?.subject||'';}
async function loadAcademic(){await runAcademic(async()=>{
 await refreshCatalogOptions();const [semesters,users,enrollments]=await Promise.all([academicRequest('/api/academic/semesters'),academicRequest('/api/users'),academicRequest('/api/admin/enrollments')]);academicUsers=users;
 el('academicCatalogs').replaceChildren(renderCatalog('groups',eduT('Группы')),renderCatalog('subjects',eduT('Дисциплины')));
 options('academicUser',users,'id','full_name');options('academicStudent',users.filter(u=>u.role==='student'),'id','full_name');fillAcademicUser();
 el('academicSemesters').replaceChildren(table([eduT('Название'),eduT('Начало'),eduT('Окончание'),eduT('Статус'),eduT('Действия')],semesters.map(s=>{const buttons=node('div');buttons.className='academic-form';buttons.append(action(eduT('Изменить'),()=>{semesterEdit=s.id;const f=el('semesterForm');f.elements.name.value=s.name;f.elements.starts_on.value=s.starts_on;f.elements.ends_on.value=s.ends_on;f.elements.active.checked=s.active;}),action(eduT('Удалить'),async()=>{if(!confirm(eduT('Удалить семестр?')))return;await academicRequest('/api/academic/semesters/'+s.id,'DELETE');await loadAcademic();}));return [s.name,s.starts_on,s.ends_on,s.active?eduT('Активный'):eduT('Неактивный'),buttons];})));
 el('academicEnrollments').replaceChildren(table([eduT('Студент'),eduT('Дисциплина'),eduT('Дата'),eduT('Действие')],enrollments.map(r=>[r.student_name||academicUsers.find(u=>u.id===r.student_id)?.full_name||'—',r.subject,r.date,action(eduT('Удалить'),async()=>{if(!confirm(eduT('Удалить запись?')))return;await academicRequest('/api/enrollments/'+r.id,'DELETE');await loadAcademic();})])));
 });}
el('academicUser').onchange=fillAcademicUser;
el('academicUserForm').onsubmit=e=>{e.preventDefault();runAcademic(async()=>{await academicRequest('/api/academic/users/'+el('academicUser').value,'PATCH',{full_name:el('academicName').value,group_name:el('academicGroup').value||null,subject:el('academicSubject').value||null});showToast(eduT('Данные сохранены'),'success');await loadAcademic();loadDashboardData();});};
el('academicEnrollForm').onsubmit=e=>{e.preventDefault();runAcademic(async()=>{await academicRequest('/api/academic/enrollments','POST',{student_id:Number(el('academicStudent').value),subject:el('academicEnrollSubject').value});showToast(eduT('Дисциплина назначена'),'success');await loadAcademic();});};
el('cancelSemester').onclick=()=>{semesterEdit=null;el('semesterForm').reset();};
el('semesterForm').onsubmit=e=>{e.preventDefault();runAcademic(async()=>{const f=e.target;await academicRequest('/api/academic/semesters'+(semesterEdit?'/'+semesterEdit:''),semesterEdit?'PATCH':'POST',{name:f.elements.name.value,starts_on:f.elements.starts_on.value,ends_on:f.elements.ends_on.value,active:f.elements.active.checked});semesterEdit=null;f.reset();await loadAcademic();});};
