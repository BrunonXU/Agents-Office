(() => {
  'use strict';
  const demo=new URLSearchParams(location.search).get('demo')==='1';
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c]);
  const shapes = {
    copy:'M9 8h11v13H9zM15 8V3H4v13h5',
    refresh:'M21 11a9 9 0 1 0-2 7M21 5v6h-6',
    pause:'M8 5v14M16 5v14',play:'M6 4v16l13-8z',
    expand:'M3 9V3h6M3 15v6h6M15 3h6v6M21 15v6h-6',
    shrink:'M9 3v6H3M21 9h-6V3M3 15h6v6M15 21v-6h6',
    pin:'M14 3l7 7-3 1-4 5v4L4 10h4l5-4zM9 15l-6 6',
    code:'M7 6l-5 6 5 6M17 6l5 6-5 6M14 4l-4 16',
    agy:'M2 19C8 18 8 4 12 4s4 14 10 15M9 15l3-4 3 4',
    history:'M3 11a9 9 0 1 1 2 7M3 4v7h6M12 7v6l4 2',
    hide:'M3 3l18 18M9 5.6a11 11 0 0 1 3-.5c5 0 8.3 3.8 10 6.9a17 17 0 0 1-3.1 4.2M6 7a16 16 0 0 0-4 5c1.8 3.3 5 7 10 7 1.9 0 3.3-.5 4.7-1.2M10 10a3 3 0 0 0 4 4',
    fold:'M5 9l7 7 7-7', unfold:'M5 15l7-7 7 7',
    mail:'M3 5h18v14H3zM3 6l9 7 9-7',
    alert:'M12 3 2 21h20zM12 10v4m0 3v.5',
    sidebar:'M3 4h18v16H3zM14 4v16M17 8h1M17 12h1',
    filter:'M3 4h18l-7 8v6l-4 3v-9z',
    zap:'M13 2 4 14h7l-1 8 10-13h-8z',
    tree:'M9 2h6v6H9zM2 16h6v6H2zM16 16h6v6h-6zM12 8v4M5 16v-4h14v4',
    close:'M5 5l14 14M19 5 5 19',right:'M9 5l7 7-7 7',left:'M15 5l-7 7 7 7',
    done:'M4 12l5 5L20 6',stopped:'M6 6h12v12H6z',waiting:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0',working:'M6 4v16l13-8z'
  };
  const icon = name => '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+shapes[name]+'"/></svg>';
  const crown = Pixel.svg('0 0 18 11',Pixel.crown());
  document.querySelectorAll('.zone').forEach((zone,i)=>{
    zone.querySelector('.scenery').innerHTML=Room.wall(i);
    zone.querySelector('.lounge').innerHTML=Room.bottom(i);
  });
  document.querySelector('.divider').innerHTML=Room.partition();
  const cat='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="32" height="32" shape-rendering="crispEdges">'+
    '<path fill="#302839" d="M1 1h3v1h1v1h1v1h4V3h1V2h1V1h3v6h1v5h-1v1h-1v1h-2v1H4v-1H2v-1H1v-1H0V7h1z"/>'+
    '<path fill="#ffa33f" d="M2 2h1v1h1v1h1v1h6V4h1V3h1V2h1v6h1v4h-2v1h-2v1H5v-1H3v-1H1V8h1z"/>'+
    '<path fill="#ed7569" d="M2 3h1v1h1v2H2zM14 3h-1v1h-1v2h2z"/>'+
    '<path fill="#d46026" d="M5 5h1v2H5zM7 5h2v3H7zM10 5h1v2h-1zM1 8h2v1H1zM13 8h2v1h-2z"/>'+
    '<path fill="#fff4d9" d="M4 12h2v-2h4v2h2v1h-1v1H5v-1H4z"/>'+
    '<path fill="#302839" d="M4 8h2v3H4zM10 8h2v3h-2zM7 10h2v1H7zM6 11h1v1H6zM9 11h1v1H9z"/>'+
    '<path fill="#fff" d="M4 8h1v1H4zM10 8h1v1h-1z"/>'+
    '<path fill="#ff8777" d="M2 11h2v1H2zM12 11h2v1h-2z"/></svg>';
  const favicon=document.createElement('link');
  favicon.rel='icon';
  favicon.type='image/svg+xml';
  favicon.sizes='any';
  favicon.href='data:image/svg+xml,'+encodeURIComponent(cat);
  for(const link of document.head.querySelectorAll('link[rel~="icon"]'))link.remove();
  document.head.append(favicon);

  $('brandIcon').innerHTML = cat;
  $('bossIcon').innerHTML = Pixel.avatar(3,true);
  $('navCrown').innerHTML = crown;
  document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
  const labels = {working:'工作中',recent:'近期活跃',waiting:'等待中',blocked:'受阻',idle:'空闲',done:'已结束',unknown:'未知'};

  const colors = ['#ffe2a0','#bde5ef','#ffd5d3','#f8d2ab','#d7ebb1','#ecdcc6','#bbd8fb','#ffcb9d','#dad1fa','#f7e6af'];
  const brand = n => n.agent==='codex'?'Codex':n.agent==='antigravity-cli'?'AGY CLI':'Antigravity';
  const platform = n => n.agent==='codex'?'codex':'antigravity';
  const chief = n => !n.parentId && !n.orphan;
  const role = n => chief(n)?'主 Agent':n.orphan?n.role:n.role==='自动审阅'?n.role:'子 Agent';
  const live = n => ['working','waiting','blocked','recent'].includes(n.status);
  const question=n=>chief(n)&&!n.stopped&&Number.isSafeInteger(n.question?.ordinal)&&
    n.question.ordinal>=0&&n.question.at>0&&n.question.at>=(n.lastUserAt||0)&&
    typeof n.question.text==='string'&&n.question.text.trim()?n.question:null;
  const work = n => n.status==='working'&&!n.stopped&&!question(n);
  const label = n => n.status==='waiting'&&n.evidence?.includes('等待输入')?'等你回复':
    work(n)&&n.agent==='codex'?'推测工作中':labels[n.status] || '未知';
  // These labels are screen-reader alternatives. The visible state is a
  // pixel sprite, so tasks stay readable even when the window is narrow.
  const stampWork=Pixel.svg('0 0 26 24',
    Pixel.bh(1,1,24,18,'#f5ffed',2)+Pixel.r(3,3,20,13,'#135541')+
    '<g class="cursor">'+Pixel.p('M5 5h2v2h2v1h2v2H9v2H7v2H5v-3h2V8H5z','#8bfcbf')+
    Pixel.r(13,11,6,2,'#ffda60')+'</g>'+Pixel.r(10,19,6,2,'#46384b')+Pixel.r(6,21,14,2,'#46384b'));
  const stampMail=Pixel.svg('0 0 27 24',
    Pixel.bh(1,5,24,17,'#ffd458',2)+Pixel.r(3,8,20,11,'#ffe89c')+
    Pixel.p('M3 7h20v2h-3v2h-3v2h-3v2h-3v-2H8v-2H5V9H3z','#a75331')+
    Pixel.p('M4 7h18v1h-3v2h-3v2h-3v1h-1v-1H9v-2H6V8H4z','#fff9dc')+
    '<g class="seal">'+Pixel.bh(18,0,9,9,'#fd6652',2)+Pixel.r(20,2,3,2,'#ffdcc5')+'</g>');
  const stampHand=Pixel.svg('0 0 30 30',
    Pixel.p('M7 15V6h1V4h4V2h1V1h4v2h1v1h4v2h1v2h3v2h1v10h-1v2h-2v2h-2v3H10v-3H8v-2H6v-3H4v-2H2v-5h4v2h1z',Pixel.ink)+
    Pixel.p('M9 17V6h2v7h2V3h3v10h2V6h3v9h2v-5h2v9h-1v2h-2v2h-2v3h-8v-3h-2v-2H8v-3H6v-2H4v-2h1v1h2v2z','#ffc634')+
    Pixel.p('M8 18h3v2h2v2h7v-1h2v-2h1v-3h2v3h-1v2h-2v2h-2v2h-8v-2h-2v-2H8z','#f08a25')+
    Pixel.r(14,4,1,8,'#fff6b1')+Pixel.r(12,14,7,2,'#ffe88a')+
    Pixel.bh(10,24,13,6,'#5d86df')+Pixel.r(12,25,4,1,'#bdeaff')+
    Pixel.p('M1 4h2v2h2v2H3V6H1zM25 4h2V2h2v2h-2v2h-2z','#b04417'));
  const canPreview=n=>chief(n)&&!work(n)&&typeof n.preview==='string'&&n.preview.trim()&&
    (!n.lastUserAt||!n.previewAt||n.previewAt>=n.lastUserAt);
  const issue=n=>!review(n)&&!n.stopped&&n.alert?.text?n.alert:null;
  const warningLine=n=>issue(n)?'<div class="issueText">'+icon('alert')+esc(n.alert.text)+'</div>':'';
  function status(n){
    const message=canPreview(n)||(chief(n)&&n.status==='waiting'&&n.evidence?.includes('等待输入'));
    const finished=n.status==='done'||(n.status==='idle'&&!n.progress?.previous&&
      n.progress?.total>0&&n.progress.done===n.progress.total);
    // A closed turn can have a reply. Keep that preview, but reserve the
    // envelope for pending messages and never tick a team still working.
    const type=n.stopped?'stopped':question(n)?'hand':issue(n)?'issue':work(n)?'working':n.status==='blocked'?'blocked':
      finished&&!n.inAction&&!n.hasIssue?'done':message?'mail':finished?'recent':n.status;
    const symbol={issue:icon('alert'),hand:stampHand,working:stampWork,mail:stampMail,waiting:icon('history'),recent:icon('history'),blocked:icon('alert'),done:icon('done'),stopped:icon('stopped'),idle:'Zz',unknown:'?'}[type];
    const desc=type==='issue'?n.alert.text:type==='hand'?'需要你决定':type==='mail'?'主 Agent 回复':type==='stopped'?'已终止':type==='done'?'本轮已结束':label(n);
    return '<span class="signal '+esc(type)+(n.agent==='codex'&&work(n)?' inferred':'')+'" role="img" aria-label="'+esc(desc)+'">'+symbol+'</span>';
  }
  const preview=n=>canPreview(n)?'<span class="preview">'+esc(n.preview)+'</span>':'';
  const picture = n => '<span class="pic" style="--bg:'+colors[n.kind]+'">'+Pixel.avatar(n.kind,chief(n))+'</span>';
  const review = n => n.model==='codex-auto-review' || n.role==='自动审阅' || n.role==='独立审阅';
  const assignment = n => n.parentId && n.role && n.role!==n.name && !['子任务','分支会话','延续会话'].includes(n.role) ? n.role : '';
  const subTitle = n => assignment(n)||n.task;
  const jump=n=>'data-view="'+esc(n.id)+'" title="查看问题"';
  const askLink=n=>'<button class="askLink" '+jump(n)+'><span>'+esc(question(n).text)+'</span>'+icon('right')+'</button>';
  const copyButton=n=>'<button class="copy" data-copy="'+esc(n.id)+'">'+icon('copy')+' 复制会话编号</button>';
  async function copyId(button){
    const id=button.dataset.copy.split(':').pop();
    try{
      await navigator.clipboard.writeText(id);
      const previous=button.innerHTML;
      button.textContent='已复制';
      button.disabled=true;
      setTimeout(()=>{button.innerHTML=previous;button.disabled=false;},1400);
    }catch{
      modal('会话编号','<input class="sessionId" readonly aria-label="会话编号" value="'+esc(id)+'">');
      const field=$('dlgBody').querySelector('.sessionId');
      field.focus();field.select();
    }
  }
  const empty = msg => '<div class="empty">'+esc(msg)+'</div>';
  const clock = new Intl.DateTimeFormat('zh-CN',{hour12:false,hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Shanghai'});
  const date = new Intl.DateTimeFormat('zh-CN',{month:'2-digit',day:'2-digit',timeZone:'Asia/Shanghai'});
  const time = t => t?clock.format(t*1000):'—';
  const stamp = t => t?date.format(t*1000)+' '+time(t):'时间未知';
  let nextAge=Infinity;
  function since(t){
    if(!t)return '时间未知';
    const age=now-t;
    if(age>=86400)return date.format(t*1000);
    const step=age<3600?60:3600;
    const units=Math.floor(Math.max(0,age)/step);
    nextAge=Math.min(nextAge,t+(units+1)*step);
    return units?units+(step===60?' 分钟前':' 小时前'):'刚刚';
  }

  // Suppress unchanged redraws so a refresh never restarts the sprites or steals focus.
  const contents = new WeakMap();
  function put(el, html){
    if(contents.get(el)===html) return;
    const prev=el.contains(document.activeElement)?document.activeElement.dataset.id:null;
    el.innerHTML=html;
    contents.set(el,html);
    if(prev) [...el.querySelectorAll('[data-id]')].find(b=>b.dataset.id===prev)?.focus({preventScroll:true});
  }
  // Retain rows by session. A new time label or selection must not remount
  // the neighbouring teams or reset an entire roster's scroll position.
  const lists=new WeakMap();
  function rows(parent,items,create,update){
    let old=lists.get(parent);
    if(!old){parent.replaceChildren();old=new Map();}
    const next=new Map();
    let cursor=parent.firstElementChild;
    for(let i=0;i<items.length;i++){
      const item=items[i],key=item.id;
      const row=old.get(key)||create(item);
      update(row,item,i);
      next.set(key,row);
      if(row!==cursor)parent.insertBefore(row,cursor);
      cursor=row.nextElementSibling;
    }
    for(const [key,row] of old)if(!next.has(key))row.remove();
    lists.set(parent,next);
  }
  function pressed(el,value){
    const state=String(value);
    if(el.getAttribute('aria-pressed')!==state)el.setAttribute('aria-pressed',state);
  }
  function text(el,value){
    if(el.textContent!==String(value))el.textContent=value;
  }
  let now=0, nodes=new Map(), groups=[], selectedTeam='', dialogId='';
  let synced=0,book=[],incomplete='';
  function serverTime(){return demo?now:now?now+(performance.now()-synced)/1000:Date.now()/1000;}
  const expanded=new Map(), folds=new Map(), busyFolds=new Map(), recentLimit=5, limit=6;
  const workKey='agents-office.workOnly.v1';
  let preferWork=false,workOnly=false,raised=[];
  if(!demo)try{preferWork=localStorage.getItem(workKey)==='1';}catch{}
  const showBranch=n=>!review(n)&&(!workOnly||n.inAction);
  const openStates=()=>workOnly?busyFolds:folds;
  let hidden=new Set(), visibilityVersion=0, saving=false, undoTimer=0;
  const byStart=(a,b)=>a.startedAt-b.startedAt||a.id.localeCompare(b.id);
  const priority=n=>({blocked:0,waiting:1,working:2,recent:3,unknown:4,idle:5,done:6})[n.status]??7;
  const mapColor=(m,index)=>chief(m)?(m.agent==='codex'?1:0):[2,4,6,8,5,7,9,3][index%8];
  const numberOf=(list,fn)=>list.filter(fn).length;
  const shortId=n=>n.id.split(':').pop().slice(0,8);
  let lastNodes;
  function organize(data){
    now=data.generatedAt;
    synced=performance.now();
    incomplete=(data.warnings||[]).join(' ');
    book=Array.isArray(data.ledger)?data.ledger:null;
    // The snapshot clock and quota can advance while all sessions stay identical.
    // Keep only the last node payload, in memory, to reuse its tree on idle polls.
    const signature=JSON.stringify(data.nodes);
    if(signature===lastNodes)return false;
    nodes=new Map(data.nodes.map(n=>[n.id,{...n,children:[]}]));
    const roots=[];
    for(const n of nodes.values()){
      const parent=nodes.get(n.parentId);
      if(parent) parent.children.push(n);
      else roots.push(n);
    }
    groups=roots.map(root=>{
      const members=[], reviews=[];
      let serial=0;
      function add(n,depth){
        n.depth=depth;
        n.root=root;
        n.kind=mapColor(n,review(n)?5:depth?serial++:0);
        if(review(n))reviews.push(n);
        else members.push(n);
        n.children.sort(byStart).forEach(x=>add(x,depth+1));
        n.inAction=!review(n)&&(work(n)||n.children.some(c=>c.inAction));
        n.hasIssue=!!issue(n)||n.children.some(c=>c.hasIssue&&!review(c));
        n.latest=Math.max(n.updatedAt,...n.children.filter(c=>!review(c)).map(c=>c.latest));
        n.children.sort((a,b)=>Number(b.inAction)-Number(a.inAction)||Number(review(a))-Number(review(b))||b.latest-a.latest||byStart(a,b));
      }
      add(root,0);
      const children=members.filter(n=>n!==root);
      const running=members.some(work);
      const updated=Math.max(root.updatedAt,...members.map(n=>n.updatedAt));
      return {id:root.id,root,members,children,reviews,updated,running};
    }).filter(g=>!review(g.root)).sort((a,b)=>b.updated-a.updated||byStart(a.root,b.root));
    const seen=new Map();
    for(const {root} of groups){
      const key=platform(root)+':'+root.name;
      if(seen.has(key)){root.duplicate=true;seen.get(key).duplicate=true;}
      seen.set(key,root);
    }
    lastNodes=signature;
    return true;
  }
  const pendingPlan=n=>!n.progress?.previous&&n.progress?.steps.find(s=>s.status==='working')?.text;
  const action=n=>{
    if(n.task==='本轮尚无任务更新') return '';
    if(n.progress?.previous) return n.task;
    return pendingPlan(n)||n.task||n.activity?.[0]?.text;
  };
  const result=n=>n.progress?.previous?'上轮计划':work(n)?'计划':'最近计划';
  function progress(n,compact=false){
    const p=n.progress;
    if(!p?.total) return '';
    const title=result(n)+'已完成 '+p.done+' / '+p.total+' 步'+(p.updatedAt?' · '+stamp(p.updatedAt):'');
    const track=p.steps.map(s=>'<i class="'+esc(s.status)+'"></i>').join('');
    return '<span class="plan'+(p.previous?' previous':'')+'" data-total="'+p.total+'" title="'+esc(title)+'">'+
      (compact&&!p.previous?'':'<span>'+result(n)+'</span>')+
      '<span aria-hidden="true" class="track">'+track+'</span><b>'+p.done+' / '+p.total+'</b></span>';
  }
  function thought(n){
    if(!work(n)||issue(n)||review(n))return '';
    const current=n.activity?.[0];
    const text=((current&&current.time>=(n.lastUserAt||0)?current.text:'')||action(n)||'').replace(/^进展 *· */,'').trim();
    return text?'<span class="thought" aria-hidden="true">'+esc(text.slice(0,18))+'</span>':'';
  }
  function portrait(n){
    const mode=work(n)?'active':['idle','done'].includes(n.status)?'rest':'awake';
    return '<span class="portrait">'+Pixel.desk(n.kind,chief(n),n.kind%3,mode)+thought(n)+status(n)+'</span>';
  }
  function seatStart(n,level){
    const state=esc(n.status)+(['idle','done'].includes(n.status)?' rest':'');
    const title=[role(n),n.name,assignment(n),label(n)].filter(Boolean).join(' · ');
    return '<button type="button" class="seat '+level+' '+state+'" data-id="'+esc(n.id)+'" '+
      'aria-label="'+esc(title)+'" style="--delay:-'+(n.kind*.42)+'s">';
  }
  function lead(n,children,mini){
    const task=action(n);
    const identity=n.duplicate?' · '+shortId(n):'';
    const roleText=n.orphan?'上级未关联':n.agent==='antigravity-cli'?'主 Agent · CLI':'主 Agent';
    const ended=numberOf(children,c=>c.status==='done');
    const delegated=ended&&!mini&&!workOnly?'<span class="no-plan">子任务已结束 <b>'+ended+' / '+children.length+'</b></span>':'';
    const text=warningLine(n)||preview(n)||(task&&task!==n.name?'<span class="action">'+esc(task.replace(/^进展 · /,''))+'</span>':'');
    const name='<strong class="title">'+esc(n.name+identity)+'</strong>';
    const time='<time title="'+stamp(n.updatedAt)+'">'+since(n.updatedAt)+'</time>';
    const heading=mini?'<span class="recentTitle">'+(chief(n)?crown:'')+name+time+'</span>':
      '<span class="leadTop"><span class="leadRole">'+(chief(n)?crown:'')+esc(roleText)+'</span>'+time+'</span>'+name;
    if(question(n)){
      return '<div class="seat lead asks" data-id="'+esc(n.id)+'"><button class="portrait" '+jump(n)+
        ' aria-label="打开问题 · '+esc(n.name)+'">'+Pixel.desk(n.kind,true,n.kind%3,'awake')+status(n)+'</button>'+
        '<span class="brief"><button type="button" class="askTitle" data-id="'+esc(n.id)+'">'+heading+
        '</button>'+askLink(n)+progress(n,mini)+'</span></div>';
    }
    return seatStart(n,'lead')+portrait(n)+'<span class="brief">'+heading+text+
      (progress(n,mini)||delegated)+'</span></button>';
  }
  function subordinate(n){
    const job=assignment(n)||n.name;
    const line=issue(n)?.text||(live(n)&&action(n)!==job?action(n):'');
    return seatStart(n,'sub')+portrait(n)+'<span class="plaque">'+
      '<strong class="job">'+esc(job)+'</strong>'+
      (line?'<span class="miniAction">'+esc(line.replace(/^进展 · /,''))+'</span>':'')+
      (progress(n,true)||'<time title="'+stamp(n.updatedAt)+'">'+since(n.updatedAt)+'</time>')+'</span></button>';
  }
  function renderBranches(rows){
    let body='',regular=[];
    function flush(){
      if(!regular.length) return;
      body+='<div class="desks" data-count="'+Math.min(regular.length,3)+'">'+regular.map(subordinate).join('')+'</div>';
      regular=[];
    }
    for(const n of rows){
      const reports=n.children.filter(showBranch);
      if(!reports.length&&!n.delegation){regular.push(n);continue;}
      flush();
      body+='<section class="delegated" data-branch="'+esc(n.id)+'">'+seatStart(n,'sub relay')+picture(n)+
        '<span class="body"><strong class="job">'+esc(nodeName(n))+'</strong>'+
        '<span class="minor">'+esc((n.delegation||'分工')+' · '+n.task)+'</span>'+progress(n,true)+'</span>'+status(n)+'</button>'+
        (reports.length?renderBranches(reports):'')+'</section>';
    }
    flush();
    return body;
  }
  function createTeam(group){
    const row=document.createElement('article');
    row.className='team';
    row.dataset.root=group.id;
    row.innerHTML='<div class="station"></div><div class="reports"></div>';
    return row;
  }
  function renderTeam(row,group,mini){
    const root=group.root;
    const children=workOnly?group.children.filter(showBranch):group.children;
    const pinned=pickedRoot===root.id;
    const issues=children.filter(issue);
    const direct=root.children.filter(showBranch);
    const busy=direct.filter(n=>n.inAction);
    const past=direct.filter(n=>!n.inAction);
    const current=children.filter(n=>n.inAction||!root.lastUserAt||n.latest>=root.lastUserAt);
    const open=openStates().get(root.id)??(pinned||(!mini&&current.length>0));
    const base=pinned||mini||!current.length?limit:Math.min(limit,direct.filter(n=>current.includes(n)).length);
    const ordered=[...busy,...past];
    const chosen=nodes.get(selectedTeam);
    if(pinned&&chosen&&chosen!==root){
      let branch=chosen;
      while(branch.parentId && branch.parentId!==root.id) branch=nodes.get(branch.parentId);
      const pos=ordered.indexOf(branch);
      if(pos>0) ordered.unshift(...ordered.splice(pos,1));
    }
    const show=ordered.slice(0,Math.max(base,busy.length)+(expanded.get(root.id)||0));
    const remaining=direct.length-show.length;
    const moreOpen=!workOnly&&expanded.has(root.id);
    const id=esc(root.id), name=esc(root.name);
    row.classList.toggle('pinned',pinned);
    row.classList.toggle('compact',mini);
    put(row.firstElementChild,(pinned?'<div class="recall">'+icon('pin')+'已选任务</div>':'')+
      lead(root,pinned?children:current,mini)+
      '<button class="hideTask" data-hide="'+id+'" aria-label="隐藏团队 '+name+'" title="隐藏团队">'+icon('hide')+'</button>');
    let body='';
    if(direct.length){
      body+='<div class="subline"><button data-fold="'+id+'" aria-expanded="'+open+'">'+
        (!current.length?'以往子任务 ':'子任务 ')+children.length+icon(open?'unfold':'fold')+'</button>'+
        (issues.length?'<button class="findIssue" data-issue="'+esc(issues[0].id)+'">'+icon('alert')+issues.length+'</button>':'')+'</div>';
      if(open){
        body+=renderBranches(show);
        if(remaining||moreOpen){
          body+='<div class="extras">'+
            (remaining?'<button data-more="'+id+'">再看 '+Math.min(remaining,limit)+' 组 · 余 '+remaining+'</button>':'')+
            (moreOpen?'<button data-less="'+id+'">收起</button>':'')+'</div>';
        }
      }
    }
    put(row.lastElementChild,body);
  }
  function renderLane(floor,picked,working,recent){
    if(!floor.querySelector('[data-section]')){
      floor.innerHTML='<div data-section="chosen"></div><div data-section="work"></div>'+
        '<div data-section="recent"><div class="sectionTitle">'+icon('history')+'最近任务</div>'+
        '<div class="recentList"></div></div>'+empty('暂无可显示的任务');
    }
    const [chosen,active,latest,placeholder]=floor.children;
    chosen.hidden=!picked;
    active.hidden=!working.length;
    latest.hidden=!recent.length;
    placeholder.hidden=!!(picked||working.length||recent.length);
    if(!placeholder.hidden)put(placeholder,workOnly?'工位空闲<button class="resumeAll" data-resume-all>查看最近任务</button>':'暂无可显示的任务');
    const full=(row,g)=>renderTeam(row,g,false);
    rows(chosen,picked?[picked]:[],createTeam,full);
    rows(active,working,createTeam,full);
    rows(latest.lastElementChild,recent,createTeam,(row,g)=>renderTeam(row,g,true));
  }
  // Large offices can have dozens of moving desks below the fold.
  const watchMotion='IntersectionObserver' in window?new IntersectionObserver(entries=>{
    for(const e of entries)e.target.classList.toggle('offstage',!e.isIntersecting);
  },{rootMargin:'40px'}):null;
  const observed=new Set();
  function visibleMotion(){
    if(!watchMotion)return;
    for(const row of observed)if(!row.isConnected){
      watchMotion.unobserve(row);
      observed.delete(row);
    }
    for(const row of document.querySelectorAll('#room .seat.working,#room .seat.waiting,#room .asks,#tree .entry:has(.signal.working,.signal.hand,.signal.mail)')){
      if(!observed.has(row)){
        observed.add(row);
        watchMotion.observe(row);
      }
    }
  }
  // Explicit team links temporarily show the complete requested chain. The
  // saved preference applies again when the user returns to the live floor.
  function syncFilters(){
    workOnly=preferWork&&!selectedTeam;
    pressed($('workOnly'),workOnly);
    $('workOnly').title=workOnly?'显示工作团队和最近任务':'只看有成员在工作的团队';
    const button=$('only');
    button.disabled=workOnly;
    pressed(button,workOnly||only);
    button.title=workOnly?'跟随办公室的「只看工作中」':only?'显示全部成员':'只看活跃成员及上级';
    button.setAttribute('aria-label',button.title);
  }
  function toggleWork(){
    preferWork=!workOnly;
    if(!demo)try{localStorage.setItem(workKey,preferWork?'1':'0');}catch{}
    busyFolds.clear();
    if(selectedTeam){change('');return;}
    syncFilters();
    if(now)render();
  }
  $('workOnly').onclick=toggleWork;
  let pickedRoot='';
  function render(){
    nextAge=Infinity;
    syncFilters();
    updateBoss();
    const picked=groups.find(g=>g.root===nodes.get(selectedTeam)?.root&&!hidden.has(g.root.id));
    pickedRoot=picked?.root.id||'';
    const visible=[];
    raised=[];
    $('back').hidden=!selectedTeam;
    $('hiddenCount').hidden=!hidden.size;
    text($('hiddenCount'),hidden.size);
    for(const key of ['codex','antigravity']){
      const lane=groups.filter(g=>platform(g.root)===key&&!hidden.has(g.root.id));
      const working=lane.filter(g=>g.running&&g!==picked).sort((a,b)=>byStart(a.root,b.root));
      const pinnedRecent=picked&&!picked.running&&platform(picked.root)===key;
      const history=lane.filter(g=>!g.running&&g!==picked).slice(0,recentLimit-(pinnedRecent?1:0));
      // Keep pending decisions accessible even when their desks are off the floor.
      for(const g of [...working,...history])if(question(g.root))raised.push(g.root);
      const recent=workOnly?[]:history;
      visible.push(...working,...recent);
      renderLane($(key),picked&&platform(picked.root)===key?picked:null,working,recent);
    }
    if(picked&&question(picked.root))raised.push(picked.root);
    $('hands').hidden=!raised.length;
    const badge=stampHand+'<b>'+raised.length+'</b>';
    put($('hands'),raised.length===1?'<button '+jump(raised[0])+' aria-label="打开待决定的问题">'+badge+'</button>':
      raised.length?'<button data-hands title="查看待决定的问题">'+badge+'</button>':'');

    const entry=nodes.get(selected);
    if(!entry || !(picked&&entry.root===picked.root||visible.some(g=>g.root===entry.root))){
      selected=(picked&&selectedTeam)||visible.find(g=>g.running)?.root.id||visible[0]?.root.id||'';
    }
    renderSide();
    visibleMotion();
  }
  const wide=matchMedia('(min-width: 1230px)');
  let selected='',only=false,sidePreference=null,lastTreeRoot='';
  function sideState(){
    const open=sidePreference??wide.matches;
    $('sidebar').hidden=!open;
    $('toggleSide').setAttribute('aria-expanded',open);
    $('toggleSide').classList.toggle('picked',open);
    if(open&&now) renderSide(true);
  }
  $('toggleSide').onclick=()=>{sidePreference=$('sidebar').hidden;sideState();};
  $('collapse').onclick=()=>{sidePreference=false;sideState();};
  wide.addEventListener('change',()=>{sidePreference=null;sideState();});
  $('only').onclick=()=>{
    if(workOnly)return;
    only=!only;
    syncFilters();
    renderSide(true);
  };
  syncFilters();
  const nodeName=n=>n.delegation?brand(n)+' · '+n.role+' '+shortId(n):n.name;
  let rosterRoot,rosterOnly;
  function createEntry(member){
    const b=document.createElement('button');
    b.dataset.id=member.id;
    b.className='entry';
    return b;
  }
  function renderSide(reveal=false){
    let n=nodes.get(selected);
    // Keep the details and the selected branch in sync even when the last tool finishes.
    const activeMembers=only||workOnly;
    if(activeMembers&&!$('sidebar').hidden){
      while(n&&!n.inAction&&n.parentId) n=nodes.get(n.parentId);
      if(n) selected=n.id;
    }
    for(const team of document.querySelectorAll('#room .team')){
      team.classList.toggle('current',team.dataset.root===n?.root.id);
    }
    for(const seat of document.querySelectorAll('#room .seat')){
      pressed(seat,seat.dataset.id===selected);
    }
    if($('sidebar').hidden)return;
    if(!n){
      rosterRoot=null;
      lists.delete($('tree'));
      put($('tree'),empty(workOnly?'没有正在工作的成员':'暂无成员'));
      put($('detail'),workOnly?'':empty('选择一个团队查看详情'));
      $('memberCount').textContent='0';
      put($('only'),stampWork+'0');
      return;
    }
    const parent=nodes.get(n.parentId);
    const root=n.root;
    const changed=root.id!==lastTreeRoot;
    lastTreeRoot=root.id;
    const tree=$('tree');
    const updated=root!==rosterRoot||activeMembers!==rosterOnly;
    if(updated){
      const items=[];
      let activeCount=0;
      function branch(x){
        if(work(x)&&!review(x))activeCount++;
        if(!activeMembers||x.inAction||x===root)items.push(x);
        for(const c of x.children)branch(c);
      }
      branch(root);
      rosterRoot=root;rosterOnly=activeMembers;
      text($('memberCount'),items.length);
      put($('only'),stampWork+activeCount+icon('filter'));
      contents.delete(tree);
      rows(tree,items,createEntry,(el,m,i)=>{
        const next=items[i+1];
        const desc=issue(m)?.text||(m.delegation?m.delegation+' · '+m.task:subTitle(m));
        const title=chief(m)?brand(m)+' · '+m.name:nodeName(m);
        const stem=m.depth?'<span class="branch" style="--pad:'+Math.min(m.depth*15,46)+'px"></span>':'';
        el.classList.toggle('continues',next?.depth===m.depth);
        if(el.title!==title)el.title=title;
        pressed(el,m===n);
        put(el,stem+picture(m)+
          '<span class="body"><span class="b-name">'+(chief(m)?crown:'')+'<span>'+esc(title)+'</span></span>'+
          '<span class="minor">'+esc(desc)+'</span></span>'+status(m));
      });
    }else{
      const prev=tree.querySelector('[aria-pressed=true]');
      const next=lists.get(tree)?.get(n.id);
      if(prev&&prev!==next)pressed(prev,false);
      if(next)pressed(next,true);
    }
    if(reveal&&updated)visibleMotion();
    if(changed) $('tree').scrollTop=0;
    if(reveal||changed){
      const button=$('tree').querySelector('[aria-pressed=true]');
      if(button){
        const t=$('tree').getBoundingClientRect(), r=button.getBoundingClientRect();
        if(r.top<t.top||r.bottom>t.bottom) $('tree').scrollTop+=r.top-t.top-(t.height-r.height)/2;
      }
    }
    const info=parent?'上级 · '+nodeName(parent):n.model;
    const ask=question(n);
    const mainMessage=canPreview(n);
    const focus=mainMessage?n.preview:[assignment(n),action(n)].filter(Boolean).join(' · ');
    put($('detail'),'<div class="identity">'+picture(n)+
      '<div class="body"><div class="role">'+esc([brand(n),role(n),n.delegation].filter(Boolean).join(' · '))+'</div>'+
      '<strong>'+esc(nodeName(n))+'</strong><div class="minor">'+esc(info)+'</div></div>'+status(n)+'</div>'+
      warningLine(n)+(ask?askLink(n):focus?'<div class="focus"><div>'+(mainMessage?'最近回复':'任务与最近动作')+
       '<time>'+since(mainMessage?n.previewAt||n.updatedAt:n.updatedAt)+'</time></div><p>'+esc(focus)+'</p></div>':'')+
      progress(n)+'<div class="foot"><button data-detail>任务详情 '+icon('right')+'</button>'+
      copyButton(n)+'</div>');
  }
  function selectMember(id,seat){
    const n=nodes.get(id);
    if(!n) return;
    selected=id;
    if(only&&!workOnly&&!n.inAction){
      only=false;
      syncFilters();
    }
    renderSide(true);
    if(!seat || $('sidebar').hidden) details(id);
  }
  sideState();
  function hiddenDialog(){
    const rows=[...hidden].map(id=>{
      const n=nodes.get(id);
      const title=n?n.name:(id.startsWith('codex:')?'Codex':'Antigravity')+' · '+id.split(':').pop().slice(0,8);
      return '<div class="hiddenRow">'+(n?picture(n):icon('hide'))+
        '<div class="body"><b>'+esc(title)+'</b>'+(n?'<div class="minor">'+brand(n)+' · '+since(n.updatedAt)+'</div>':'')+'</div>'+
        '<button class="restore" data-restore="'+esc(id)+'">恢复</button></div>';
    });
    modal('已隐藏的团队',rows.join('')||empty('没有隐藏的团队'),'hidden');
  }
  // Never replay completed history on load. A team can finish between polls,
  // or the last active worker can finish after its lead has already replied.
  const turns=new Map(), reports=[];
  let baseline=0, displaying=null, timer=0;
  function watchReports(){
    for(const {root:n,children} of groups){
      if(!chief(n)) continue;
      const previous=turns.get(n.id);
      const turn=previous||{last:0,workers:new Set()};
      turns.set(n.id,turn);
      const finished=n.finishedAt||0;
      const asked=n.lastUserAt||0;
      if(asked>turn.asked || !previous){
        turn.workers.clear();
        turn.asked=asked;
        turn.pending=0;
      }
      for(const child of children){
        if(work(child)||(['blocked','waiting'].includes(child.status)&&child.updatedAt>=asked))
          turn.workers.add(child.id);
        else if(child.stopped||['idle','done'].includes(child.status)) turn.workers.delete(child.id);
      }
      if(finished>turn.last){
        turn.last=finished;
        // A reappearing historical index row doesn't count as a new turn.
        if((baseline && (finished>=baseline || previous?.busy))||turn.workers.size)
          turn.pending=finished;
      }
      turn.busy=work(n);
      if(hidden.has(n.id)||n.stopped||n.hasIssue||question(n)||finished<asked||n.status==='blocked'){
        turn.pending=0;
        continue;
      }
      if(turn.pending && turn.pending===finished && !n.inAction && !turn.workers.size){
        reports.push({id:n.id,stamp:finished});
        turn.pending=0;
      }
    }
    // Keep the first snapshot time so a delayed index write can still trigger its card.
    if(!baseline) baseline=now;
    showReport();
  }
  const card=$('report');
  function dismiss(){
    if(displaying) reports.shift();
    displaying=null;
    clearTimeout(timer);
    card.hidden=true;
    card.replaceChildren();
    showReport();
  }
  function countdown(){
    clearTimeout(timer);
    if(displaying&&!document.hidden&&!$('modal').open&&!card.matches(':hover,:focus-within'))
      timer=setTimeout(dismiss,9000);
  }
  function showReport(){
    for(let i=reports.length-1;i>=0;i--){
      const item=reports[i], n=nodes.get(item.id);
      if(!n || !chief(n) || hidden.has(item.id) || n.stopped || n.inAction || question(n) ||
         n.finishedAt!==item.stamp || (n.lastUserAt||0)>item.stamp) reports.splice(i,1);
    }
    if(displaying && displaying!==reports[0]){
      clearTimeout(timer);
      displaying=null;
      card.hidden=true;
      card.replaceChildren();
    }
    if(displaying||!reports.length||document.hidden||$('modal').open) return;
    displaying=reports[0];
    const n=nodes.get(displaying.id), p=n.progress;
    const summary=canPreview(n)?n.preview:p?.total&&!p.previous?
      '计划步骤已完成 '+p.done+' / '+p.total+'。':'本轮任务已结束。';
    card.innerHTML='<div class="reportHead">'+picture(n)+'<div class="body"><span>'+
      icon('done')+'下班汇报 · '+esc(brand(n))+'</span><strong>'+esc(n.name)+'</strong></div>'+
      '<button class="iconbtn" data-dismiss-report aria-label="收起汇报">'+icon('close')+'</button></div>'+
      '<p>'+esc(summary)+'</p><button data-view="'+esc(n.id)+'">任务详情 '+icon('right')+'</button>';
    card.hidden=false;
    countdown();
  }
  card.addEventListener('click',e=>{
    const hit=e.target.closest('[data-dismiss-report],[data-view]');
    if(hit) setTimeout(dismiss,0);
  });
  card.onmouseenter=card.onfocusin=()=>clearTimeout(timer);
  card.onmouseleave=card.onfocusout=()=>setTimeout(countdown,0);
  $('modal').addEventListener('close',()=>{showReport();countdown();});
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden) clearTimeout(timer);
    else countdown();
  });

  function feedback(text,id){
    clearTimeout(undoTimer);
    $('feedback').innerHTML=esc(text)+(id?' <button data-restore="'+esc(id)+'">撤销</button>':'');
    $('feedback').hidden=!text;
    undoTimer=setTimeout(()=>$('feedback').hidden=true,6000);
  }
  async function visibility(update,signal){
    if(demo){
      const next=new Set(hidden);
      if(update?.hidden)next.add(update.id);
      else if(update)next.delete(update.id);
      return next;
    }
    const res=await fetch('/office/hidden.json',update?{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(update),signal
    }:{cache:'no-store',signal});
    if(!res.ok) throw Error('visibility');
    const data=await res.json();
    if(!Array.isArray(data.hidden)) throw Error('visibility');
    return new Set(data.hidden);
  }
  async function setHidden(id,hide){
    if(saving) return;
    saving=true;
    visibilityVersion++;
    const abort=new AbortController(), timer=setTimeout(()=>abort.abort(),10000);
    try{
      hidden=await visibility({id,hidden:hide},abort.signal);
      if(hide&&pickedRoot===id){
        if(!demo)history.replaceState(null,'',location.pathname);
        selectedTeam='';
      }
      if(!hide && $('modal').open) $('modal').close();
      if(!hide){
        const g=groups.find(x=>x.root.id===id);
        // Bring a restored entry into view even if it has aged out of the top five.
        if(g&&!g.running&&!workOnly){
          const lane=groups.filter(x=>!x.running&&!hidden.has(x.root.id)&&platform(x.root)===platform(g.root));
          if(lane.indexOf(g)>=recentLimit) change(id);
        }
      }
      render();
      showReport();
      feedback(hide?'已隐藏团队':'已恢复团队',hide?id:'');
    }catch{
      if($('modal').open) $('modal').close();
      feedback('未能保存，请重试');
    }finally{
      clearTimeout(timer);
      visibilityVersion++;
      saving=false;
    }
  }
  function modal(title,html,id=''){
    const previous=$('modal').open && dialogId===id ? $('dlgBody').scrollTop : 0;
    dialogId=id;
    text($('dlgTitle'),title);
    put($('dlgBody'),html);
    $('dlgBody').scrollTop=previous;
    clearTimeout(timer);
    if(!$('modal').open) $('modal').showModal();
  }
  function handList(){
    modal('需要你决定',raised.map(n=>'<div class="decision"><strong>'+
      esc(brand(n)+' · '+n.name)+'</strong>'+askLink(n)+'</div>').join(''),'hands');
  }
  function openPicker(){
    contents.delete($('dlgBody'));
    modal('查找任务','<input type="search" id="query" placeholder="搜索平台、任务名或分工" aria-label="搜索任务"><div id="results"></div>');
    const search=()=>{
      const term=$('query').value.trim().toLowerCase();
      const displayed=new Set([...document.querySelectorAll('#room .team')].map(el=>el.dataset.root));
      const matches=groups.filter(g=>!hidden.has(g.root.id)&&(term?
        g.members.some(n=>[n.id,brand(n),n.role,n.name,n.task,n.delegation].join(' ').toLowerCase().includes(term)):
        displayed.has(g.root.id)));
      $('results').innerHTML=matches.map(({root:n,children,updated})=>{
        return '<button class="dialogEntry" data-team="'+esc(n.id)+'">'+picture(n)+
          '<span class="body"><span class="b-name">'+esc(n.name)+'</span>'+
          '<span class="minor">'+brand(n)+' · '+children.length+' 个子任务 · '+since(updated)+(n.duplicate?' · '+esc(shortId(n)):'')+
          '</span></span>'+status(n)+icon('right')+'</button>';
      }).join('')||empty('没有匹配的任务');
    };
    $('query').oninput=search;
    search();
    $('query').focus();
  }
  function related(m,relation){
    return '<button class="dialogEntry" data-id="'+esc(m.id)+'">'+picture(m)+
      '<span class="body"><span class="b-name">'+esc(m.name)+'</span><span class="minor">'+esc(relation)+'</span></span>'+status(m)+icon('right')+'</button>';
  }
  function details(id){
    const n=nodes.get(id);
    if(!n) return;
    const m=n.progress;
    const plan=m?'<h3>'+result(n)+' · '+m.done+' / '+m.total+' 步'+(m.updatedAt?'<time>'+stamp(m.updatedAt)+'</time>':'')+'</h3>'+
      m.steps.map(s=>'<div class="step '+esc(s.status)+'">'+icon(s.status)+'<span>'+esc(s.text)+'</span></div>').join(''):'<div class="meta">未上报计划步骤</div>';
    const parent=nodes.get(n.parentId);
    const children=n.children.filter(c=>!review(c)).sort((a,b)=>priority(a)-priority(b)||b.updatedAt-a.updatedAt);
    const history=(n.activity||[]).map(a=>'<div class="act"><time>'+stamp(a.time)+'</time>'+esc(a.text)+'</div>').join('');
    const reviewed=n.children.filter(review).length;
    modal('任务详情',(fromBrief?'<button class="toBrief" data-back-brief>'+icon('left')+'老板汇报</button>':'')+'<div class="identity">'+picture(n)+'<div class="body"><strong>'+esc(nodeName(n))+'</strong>'+
      '<div class="minor">'+esc([brand(n),role(n),n.delegation,n.model].filter(Boolean).join(' · '))+'</div></div>'+status(n)+'</div>'+
      '<div class="meta">'+stamp(n.updatedAt)+(n.agent==='codex'&&work(n)?' · 根据近期工具调用推测':'')+'</div>'+
      warningLine(n)+(question(n)?'<div class="askLink">'+esc(question(n).text)+'</div>':canPreview(n)?'<blockquote>'+esc(n.preview)+'</blockquote>':'')+
      (assignment(n)?'<p>分工 · '+esc(n.role)+'</p>':'')+
      (n.task!==n.name?'<p>'+esc(n.task)+'</p>':'')+plan+
      (parent?'<h3>上级</h3>'+related(parent,subTitle(parent)):'')+
      (children.length?'<h3>直属子任务 · '+children.length+'</h3>'+children.map(c=>related(c,subTitle(c))).join(''):'')+
      (reviewed?'<button class="reviewLink" data-review="'+esc(n.root.id)+'">查看团队自动审阅'+icon('right')+'</button>':'')+
      (history?'<h3>最近动态 · 上海时间</h3>'+history:'')+
      '<div class="foot">'+copyButton(n)+'</div>',n.id);
  }
  function reviews(id){
    const g=groups.find(group=>group.root.id===id);
    if(!g){modal('自动审阅',empty('暂无记录'));return;}
    modal('自动审阅 · '+g.reviews.length,g.reviews.slice().sort((a,b)=>b.updatedAt-a.updatedAt)
      .map(n=>related(n,stamp(n.updatedAt)+' · '+n.task)).join(''),'review/'+id);
  }
  function change(next,push=true){
    selectedTeam=next;selected=next;
    syncFilters();
    expanded.clear();folds.clear();
    if(push&&!demo){
      const url=new URL(location.pathname,location.origin);
      if(next) url.searchParams.set('team',next);
      history.pushState(null,'',url);
    }
    if(now) render();
    window.scrollTo(0,0);
  }
  function fromURL(){ change(new URL(location.href).searchParams.get('team')||'',false); }
  window.addEventListener('popstate',fromURL);
  document.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(!b) return;
    const d=b.dataset;
    if(d.copy)copyId(b);
    else if(d.view)details(d.view);
    else if(d.id){
      if($('modal').open) details(d.id);
      else selectMember(d.id,true);
    }
    else if(d.period) openBrief(d.period);
    else if(d.day) { dayOffset=Math.max(0,Math.min(6,dayOffset+Number(d.day)));drawBrief();$('dlgBody').scrollTop=0; }
    else if(d.issue) details(d.issue);
    else if('backBrief' in d) drawBrief();
    else if('hands' in d) handList();
    else if('detail' in d) details(selected);
    else if('resumeAll' in d&&workOnly)toggleWork();
    else if(d.hide) setHidden(d.hide,true);
    else if(d.restore) setHidden(d.restore,false);
    else if(d.fold){
      openStates().set(d.fold,b.getAttribute('aria-expanded')!=='true');
      render();
    }
    else if(d.review) reviews(d.review);
    else if(d.team){ $('modal').close();change(d.team); }
    else if(d.more){ expanded.set(d.more,(expanded.get(d.more)||0)+limit);render(); }
    else if(d.less){
      expanded.delete(d.less);
      render();
      [...document.querySelectorAll('.team')].find(el=>el.dataset.root===d.less)?.scrollIntoView({block:'nearest'});
    }
  });
  $('choose').onclick=openPicker;
  $('hidden').onclick=hiddenDialog;
  $('back').onclick=()=>change('');
  $('close').onclick=()=>$('modal').close();
  $('modal').onclick=e=>{ if(e.target===$('modal')) $('modal').close(); };
  function toggle(el,shape,title){
    el.innerHTML=icon(shape); el.title=title;el.setAttribute('aria-label',title);
  }
  function motion(still){
    document.body.classList.toggle('still',still);
    toggle($('motion'),still?'play':'pause',still?'播放动画':'暂停动画');
  }
  motion(matchMedia('(prefers-reduced-motion: reduce)').matches);
  $('motion').onclick=()=>motion(!document.body.classList.contains('still'));
  $('expand').hidden=!document.fullscreenEnabled;
  $('expand').onclick=async()=>{
    try{if(document.fullscreenElement) await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
    catch{ $('expand').hidden=true; }
  };
  document.addEventListener('fullscreenchange',()=>toggle($('expand'),document.fullscreenElement?'shrink':'expand',document.fullscreenElement?'退出全屏':'全屏'));
  // Reports stay in this office. Keep gap IDs, timestamps and counts only,
  // never titles or message text. All windows use the server clock in Shanghai.
  const visitKey='agents-office.visit.v1', DAY=86400;
  const dayOf=t=>Math.floor((t+28800)/DAY)*DAY-28800;
  let visit={seen:0,from:0,unread:false},welcomeTimer,period='today',dayOffset=0,fromBrief=false;
  function storeVisit(){
    if(demo)return;
    try{localStorage.setItem(visitKey,JSON.stringify(visit));}catch{}
  }
  function trackVisit(){
    let last=visit;
    try{
      const saved=JSON.parse(localStorage.getItem(visitKey));
      if(saved&&Number.isSafeInteger(saved.seen)&&saved.seen>=last.seen&&saved.seen<=now)last=saved;
    }catch{}
    if(visit.seen>now)return;
    const returned=last.seen>0&&now-last.seen>=15;
    const from=returned?last.seen:last.from;
    const until=returned?now:last.until;
    const valid=Number.isSafeInteger(from)&&from>0&&Number.isSafeInteger(until)&&
      until>=from&&until<=now&&until>=dayOf(now)-6*DAY;
    visit={seen:now,from:valid?from:0,until:valid?until:0,unread:valid&&!!last.unread,
      changes:valid&&Array.isArray(last.changes)?last.changes:[]};
    if(returned){
      reports.length=0;turns.clear();baseline=0;dismiss();
      // Freeze the return snapshot so later work never gets attributed to the time away.
      visit.changes=collect(dayOf(now)-6*DAY,now,last.seen)
        .map(({id,at,reply,ended,subs,casts})=>[id,at,reply,ended,subs,casts]);
      const changed=visit.changes.length;
      visit.unread=changed>0;
      const welcome=$('welcome');
      clearTimeout(welcomeTimer);
      welcome.hidden=!changed;
      if(changed){
        put(welcome,stampMail+'离开后有 '+changed+' 个团队更新'+icon('right'));
        welcomeTimer=setTimeout(()=>welcome.hidden=true,12000);
      }
    }
    storeVisit();
  }
  function attention(){
    return groups.filter(g=>chief(g.root)&&!hidden.has(g.root.id))
      .flatMap(g=>g.members.filter(m=>question(m)||issue(m)))
      .sort((a,b)=>Number(!!question(b))-Number(!!question(a))||b.updatedAt-a.updatedAt);
  }
  function updateBoss(){
    const size=attention().length,count=$('bossCount');
    text(count,size||'');
    $('boss').title='老板汇报'+(size?' · '+size+' 件需留意':'')+(visit.unread?' · 离开后有更新':'');
    const changed=visit.unread?awayBook().length:0;
    count.hidden=!size&&!changed;
    const welcome=$('welcome');
    if(!changed)welcome.hidden=true;
    else if(!welcome.hidden)put(welcome,stampMail+'离开后有 '+changed+' 个团队更新'+icon('right'));
  }
  // A stand-alone walkthrough or an older local server only supplies one snapshot.
  function snapshotBook(){
    return groups.filter(g=>chief(g.root)).map(({root,children,updated})=>{
      const days={};
      function record(t){
        if(!t)return;
        const d=days[dayOf(t)]??={at:0,reply:0,subs:[],casts:[]};
        d.at=Math.max(t,d.at);
        return d;
      }
      record(updated);
      const t=root.finishedAt||question(root)?.at;
      if(t)record(t).reply=t;
      if(root.finishedAt&&!root.inAction&&!children.some(issue))record(t).ended=t;
      for(const m of children){
        if(!m.startedAt||['分支会话','延续会话'].includes(m.role))continue;
        const d=record(m.startedAt);
        d.subs.push(m.startedAt);
        if(m.delegation&&root.agent!=='codex'&&m.agent==='codex')d.casts.push(m.startedAt);
      }
      return {id:root.id,agent:root.agent,name:root.name,days};
    });
  }
  function collect(start,end,after=0){
    const result=[];
    const inside=t=>t&&t>after&&t>=start&&t<=end;
    for(const entry of book??snapshotBook()){
      if(hidden.has(entry.id))continue;
      const team={...entry,at:0,reply:0,ended:0,subs:0,casts:0};
      for(const day of Object.values(entry.days)){
        if(!inside(day.at))continue;
        team.at=Math.max(team.at,day.at);
        if(inside(day.reply))team.reply=Math.max(team.reply,day.reply);
        if(inside(day.ended))team.ended=Math.max(team.ended,day.ended);
        team.subs+=day.subs.filter(inside).length;
        team.casts+=day.casts.filter(inside).length;
      }
      if(team.at)result.push(team);
    }
    return result.sort((a,b)=>b.at-a.at);
  }
  function awayBook(){
    const today=dayOf(now);
    if(demo)return collect(today-6*DAY,now,now-1800);
    if(!visit.from||!visit.changes?.length)return [];
    const catalog=new Map((book??snapshotBook()).map(entry=>[entry.id,entry]));
    const result=[];
    for(const row of visit.changes){
      if(!Array.isArray(row)||row.length!==6||!row.slice(1).every(x=>Number.isSafeInteger(x)&&x>=0))continue;
      const [id,at,reply,ended,subs,casts]=row;
      if(catalog.has(id)&&!hidden.has(id)&&at>=today-6*DAY&&at>visit.from&&at<=visit.until)
        result.push({...catalog.get(id),at,reply,ended,subs,casts});
    }
    return result;
  }
  function briefQuota(key){
    const {old,rows}=quotaView(key);
    if(!rows.length)return '';
    const group=rows[0].label;
    const info=rows.filter(r=>r.label===group).slice(0,2).map(r=>
      '<span class="'+(r.remaining<=10?'danger':r.remaining<=20?'low':'')+'">'+
      esc(windowLabel(r.minutes)+' '+percent(r.remaining))+'</span>').join(' · ');
    return '<small>'+(key==='antigravity'?esc(group)+' ':'')+(old?'旧快照 ':'剩余 ')+info+'</small>';
  }
  function briefRow(entry,reason='',historical=false,after=0){
    const n=nodes.get(entry.id);
    const warning=!!reason;
    const name=warning&&n.parentId?n.root.name+' › '+(assignment(n)||n.name):n?.name||entry.name;
    const gap=period==='away'&&!demo;
    const limit=gap?visit.until:dayOf(entry.at||entry.updatedAt)+DAY-1;
    const previewOK=n&&n.previewAt<=limit&&canPreview(n)&&n.previewAt>after&&dayOf(n.previewAt)===dayOf(entry.at)&&
      (entry.reply||question(n)||n.previewAt>=entry.at-60);
    const desc=reason||(previewOK?n.preview:'')||
      (n&&n.updatedAt>after&&n.updatedAt<=limit&&dayOf(n.updatedAt)===dayOf(entry.at)?
        ((/^步骤 \d+$/.test(action(n))?n.activity?.find(e=>!/^步骤 \d+$/.test(e.text)&&e.time>after&&e.time<=limit)?.text:action(n))||''):'')||
      [entry.reply?'主 Agent 已回复':'',entry.subs?'新增 '+entry.subs+' 名子 Agent':''].filter(Boolean).join(' · ');
    const stampAt=entry.at||entry.updatedAt;
    const sprite=n||{...entry,kind:entry.agent==='codex'?1:0};
    const indicator=warning?status(n):entry.ended?
      '<span class="signal done" aria-label="本轮已结束">'+icon('done')+'</span>':historical||gap||!n?
      (entry.reply?'<span class="signal mail" aria-label="主 Agent 有回复">'+stampMail+'</span>':''):
      status(n);
    const content=picture(sprite)+'<span class="brBody"><strong>'+esc(name)+'</strong>'+
      (desc&&desc!==name?'<span>'+esc(desc)+'</span>':'')+'</span>'+
      '<span class="brTail"><span>'+esc(brand(n||entry))+'</span><time title="'+stamp(stampAt)+'">'+
      (dayOf(stampAt)!==dayOf(now)&&period==='away'?date.format(stampAt*1000)+' ':'')+time(stampAt).slice(0,5)+'</time></span>'+indicator;
    return n?'<button class="briefTeam'+(warning?' concern':'')+'" data-id="'+esc(n.id)+'">'+content+icon('right')+'</button>':
      '<button class="briefTeam" title="复制会话编号" data-copy="'+esc(entry.id)+'">'+content+icon('copy')+'</button>';
  }
  function openBrief(next='today'){
    period=next;dayOffset=0;
    if(next==='away'){
      visit.unread=false;$('welcome').hidden=true;storeVisit();updateBoss();
    }
    drawBrief();$('dlgBody').scrollTop=0;
  }
  function redrawBriefIfOpen(){if($('modal').open&&dialogId==='brief')drawBrief();}
  function drawBrief(){
    fromBrief=true;
    if(!now){modal('老板汇报',empty('正在同步…'),'brief');return;}
    const away=period==='away',history=!away&&dayOffset>0;
    const earliest=dayOf(now)-6*DAY,day=dayOf(now)-dayOffset*DAY;
    const start=away?earliest:day,end=away?now:Math.min(now,day+DAY-1);
    const sinceAway=demo?now-1800:visit.from;
    const rows=away?awayBook():collect(start,end);
    const returnedAt=demo?now:visit.until;
    const concerns=history?[]:attention();
    const tally=(key,items=rows)=>items.reduce((s,n)=>s+n[key],0);
    const signal=(label,value)=>'<div><b>'+value+'</b>'+label+'</div>';
    const nav=(change,label,disabled)=>'<button data-day="'+change+'" title="'+label+'" aria-label="'+label+'" '+
      (disabled?'disabled':'')+'>'+icon(change<0?'right':'left')+'</button>';
    const heading=away?(sinceAway?(sinceAway<earliest?'近 7 天':stamp(sinceAway).slice(0,-3)+' – '+(dayOf(sinceAway)===dayOf(returnedAt)?
      time(returnedAt).slice(0,-3):stamp(returnedAt).slice(0,-3))):'上次离开后'):
      nav(1,'前一天',dayOffset===6)+date.format(day*1000)+(history?'':' 今天')+nav(-1,'后一天',!history);
    let html='<section id="brief"><div class="brTop"><div class="brTabs">'+
      '<button data-period="today" aria-pressed="'+!away+'">每日汇报</button>'+
      '<button data-period="away" aria-pressed="'+away+'">离开期间'+(visit.unread?'<i></i>':'')+'</button>'+
      '</div><div class="brDate">'+heading+'<small>上海</small></div></div>';
    if(incomplete)html+='<div class="brPartial">'+esc(incomplete)+'</div>';
    if(!away||sinceAway){
      html+='<div class="brStats">'+signal('活跃团队',rows.length)+signal('主 Agent 有回复',rows.filter(n=>n.reply).length)+
        signal('新增子 Agent',tally('subs'))+signal('Gemini → Codex',tally('casts'))+'</div><div class="brLanes">';
      for(const key of ['codex','antigravity']){
        const items=rows.filter(n=>platform(n)===key);
        html+='<div>'+icon(key==='codex'?'code':'agy')+'<div><strong>'+brand({agent:key})+'</strong>'+
          '<span>'+items.length+' 团队 · '+tally('subs',items)+' 子 Agent</span>'+(history?'':briefQuota(key))+'</div></div>';
      }
      html+='</div>';
    }
    if(concerns.length)html+='<h3>现在需要你留意 <b>'+concerns.length+'</b></h3>'+
      concerns.map(n=>briefRow(n,question(n)?.text||issue(n).text)).join('');
    const title=history?'当天更新':away?'离开期间的更新':'今日更新';
    const finished=rows.filter(r=>r.ended).length;
    html+='<h3>'+title+' <b>'+rows.length+'</b>'+
      (finished&&!history?'<span class="brDone">'+icon('done')+'本轮已收尾 '+finished+'</span>':'')+'</h3>';
    html+=rows.map(r=>briefRow(r,'',history,away?sinceAway:day-1)).join('')||
      '<p class="brEmpty">'+(away&&!sinceAway?'首次打开。下次回来时，这里会汇总离开后的变化。':'这段时间没有团队更新。')+'</p>';
    modal('老板汇报',html+'</section>','brief');
  }
  $('boss').onclick=()=>openBrief();
  $('welcome').onclick=()=>openBrief('away');
  $('modal').addEventListener('close',()=>{fromBrief=false;});

  // A self-contained example. All tasks and readings below are invented.
  function walkthrough(){
    const at=Date.UTC(2026,4,18,6,36,0)/1000;
    const nodes=[];
    function add(agent,name,task,status,age,parentId=null,steps=[]){
      const id=agent+':demo-'+String(nodes.length+1).padStart(2,'0');
      const updatedAt=at-age*60;
      const n={id,agent,name,task,parentId,role:parentId?'子任务':'主会话',status,
        startedAt:updatedAt-1500,updatedAt,activity:[{text:task,time:updatedAt}]};
      if(steps.length){
        const done=steps.indexOf(task);
        n.progress={done,total:steps.length,steps:steps.map((text,i)=>({
          text,status:i<done?'done':i===done?'working':'waiting'
        }))};
      }
      if(status==='done'&&!parentId)Object.assign(n,{preview:task,previewAt:updatedAt,finishedAt:updatedAt});
      nodes.push(n);
      return n;
    }
    const dev=add('codex','搭建城市漫游地图','接入街区搜索','working',0,null,
      ['整理地标坐标','绘制街区边界','接入街区搜索','验证路线收藏','打包预览']);
    const tiles=add('codex','地图渲染','优化瓦片缓存','working',1,dev.id);
    const routes=add('codex','路线规划','校验步行距离','working',0,dev.id);
    const data=add('codex','数据清洗','合并重复地标','done',3,dev.id);
    for(const [parent,name,age] of [[routes,'路线连通性',2],[tiles,'边界与缩放',4],[data,'地名一致性',6]]){
      add('codex',name,'核对'+name,'done',age,parent.id).role='自动审阅';
    }
    const art=add('antigravity','设计旅行手帐','绘制城市印章','working',1,null,
      ['选定主色','绘制城市印章','排版行程卡片','导出插画']);
    add('antigravity','插画设计','绘制地标剪影','working',0,art.id);
    add('antigravity','版式设计','调整卡片留白','working',1,art.id);
    add('antigravity','配色方案','对比暖色样张','done',5,art.id);
    const ask=add('antigravity','挑选导览封面','确认封面配色','waiting',3);
    ask.question={ordinal:1,text:'封面用日落橙还是海湾蓝？',at:ask.updatedAt};
    const history=[
      ['导出离线地图','12 个街区的地图均可离线使用。','整理街区故事','整理了 8 篇街区故事。'],
      ['适配深色主题','地图标注已通过对比度检查。','生成路线海报','已导出三套海报。'],
      ['生成地点索引','已添加地铁站和博物馆。','校对导览文案','统一了地名写法。'],
      ['优化照片加载','已加入缩略图缓存。','设计纪念票根','已更新日期和字体。'],
      ['检查路线分享','所有示例路线均可访问。','整理旅行清单','已按出发日期排序。']
    ];
    history.forEach(([a,b,c,d],i)=>{
      add('codex',a,b,'done',5+i*9);
      add('antigravity',c,d,'done',8+i*10);
    });
    document.body.classList.add('demo');
    $('sync').textContent='演示 · '+time(at).slice(0,5);
    $('refresh').hidden=true;
    organize({generatedAt:at,nodes});
    for(const key of quotaKeys){
      const level=key==='codex'?78:64;
      quotas.set(key,{at,rows:[
        {label:key==='codex'?'Codex':'Gemini',minutes:300,remaining:level,reset:at+8100},
        {label:key==='codex'?'Codex':'Gemini',minutes:10080,remaining:level-15,reset:at+248400}
      ]});
      quotaSummary(key);
    }
    selected=dev.id;
    render();
  }


  const quotas=new Map(),quotaKeys=['codex','antigravity'],loadingQuota=new Set();
  const windowLabel=m=>m===10080?'周':m===1440?'日':m%60===0?m/60+'h':m+' 分钟';
  const percent=x=>x>0&&x<1?'<1%':x<100&&x>99?'>99%':Math.round(x)+'%';
  const quotaEpoch=x=>Number.isSafeInteger(x)&&x>0&&x<=253402300799;
  function quotaView(key,t=serverTime()){
    const q=quotas.get(key),at=quotaEpoch(q?.at)?q.at:0;
    const records=(at&&Array.isArray(q.rows)?q.rows:[]).filter(x=>x&&typeof x.label==='string'&&
      Number.isFinite(x.remaining)&&x.remaining>=0&&x.remaining<=100&&
      Number.isInteger(x.minutes)&&x.minutes>0&&x.minutes<=525600&&
      (x.reset==null||x.reset===0||quotaEpoch(x.reset)));
    const old=!!q?.stale||t>=at+120;
    // A timed-out request may keep a cached reading for at most ten minutes.
    // Never infer a refill from the clock reaching a reset boundary.
    const expired=x=>(x.reset>0&&x.reset<=t)||((q.stale||!x.reset)&&t>=at+600);
    return {q,at,old,records,expired,rows:records.filter(x=>!expired(x))};
  }
  function quotaRows(key){return quotaView(key).rows;}
  function quotaBar(row){
    const left=row.remaining,level=left<=10?'critical':left<=20?'low':'normal';
    return '<span class="bucket '+level+'"><span>'+esc(windowLabel(row.minutes))+'</span><i><b style="width:'+left+
      '%"></b></i><strong>'+esc(percent(left))+'</strong></span>';
  }
  function quotaCountdown(seconds,compact){
    const n=Math.ceil(seconds),days=Math.floor(n/86400),hours=Math.floor(n%86400/3600);
    const minutes=Math.floor(n%3600/60),s=n%60,pad=x=>String(x).padStart(2,'0');
    if(compact){
      if(days)return days+'天'+hours+'时';
      if(hours)return hours+'时'+pad(minutes)+'分';
      return (minutes?minutes+'分':'')+pad(s)+'秒';
    }
    return (days?days+' 天 ':'')+pad(hours)+':'+pad(minutes)+':'+pad(s);
  }
  function tickQuotaText(scope,t){
    for(const el of scope.querySelectorAll('[data-q-reset]')){
      const seconds=Number(el.dataset.qReset)-t;
      const text=t>0&&seconds>0?quotaCountdown(seconds,el.classList.contains('qshort')):'—';
      if(el.textContent!==text)el.textContent=text;
    }
  }
  const quotaNext=new Map();
  function quotaSummary(key,t=serverTime()){
    const {q,at,rows,records,old}=quotaView(key,t);
    const group=rows[0]?.label,primary=rows.filter(r=>r.label===group).slice(0,2);
    const next=primary.filter(r=>r.reset>0).sort((a,b)=>a.reset-b.reset)[0];
    const btn=$('quota-'+key);
    btn.hidden=!rows.length;
    const label=(key==='antigravity'?group+' ':'')+(old?'旧快照':'剩余');
    const hint=next?esc(next.label+' · '+windowLabel(next.minutes)+' · '+stamp(next.reset)+' 重置（上海）'):'';
    const clock=next?'<span class="qnext" title="'+hint+'">'+icon('history')+
      '<span class="qshort" data-q-reset="'+next.reset+'"></span></span>':'';
    put(btn,rows.length?'<span class="qname">'+esc(label)+'</span>'+primary.map(quotaBar).join('')+clock+icon('right'):'');
    btn.classList.toggle('stale',old);
    btn.title=(at?'更新于 '+stamp(at)+'（上海） · ':'')+'查看全部额度及重置时间';
    tickQuotaText(btn,t);
    if($('modal').open&&dialogId==='quota/'+key)quotaDetail(key,t);
    // Only a freshness or reset boundary changes the set of displayed rows.
    quotaNext.set(key,Math.min(Infinity,...[at+120,at+600,...rows.map(x=>x.reset)].filter(x=>x>t)));
  }
  function quotaDetail(key,t=serverTime()){
    const {q,at,old,records,expired}=quotaView(key,t);
    const source={session:'最近会话快照',account:'Codex',ide:'Antigravity IDE'}[q?.source];
    let html='',last=null;
    for(const row of records){
      if(row.label!==last){html+='<h3>'+esc(row.label)+'</h3>';last=row.label;}
      const past=expired(row);
      const meter=past?'<span class="qexpired">'+esc(windowLabel(row.minutes))+' · 读数已过期</span>':quotaBar(row);
      const countdown=past?'':'<strong><span data-q-reset="'+row.reset+'"></span> 后重置</strong>';
      const when=row.reset?countdown+'<time datetime="'+new Date(row.reset*1000).toISOString()+'">'+
        stamp(row.reset)+(past?' 重置':'')+'</time>':'未上报重置时间';
      html+='<div class="qrow">'+meter+'<div class="qreset">'+when+'</div></div>';
    }
    html+=records.length?'<div class="meta">'+esc(source||'额度读数')+' · '+stamp(at)+' · 上海时间'+
      (old?' · 旧快照':'')+'</div>':
      empty('暂无额度读数');
    if(!demo)html+='<div class="meta qsync">页面可见时每 30 秒查询一次，切回时立即更新。</div>';
    // The office itself polls every five seconds. Keep scroll and selection intact.
    if(!$('modal').open||dialogId!=='quota/'+key||contents.get($('dlgBody'))!==html)
      modal('剩余额度',html,'quota/'+key);
    tickQuotaText($('dlgBody'),t);
  }
  async function fetchQuota(key){
    if(loadingQuota.has(key)||document.hidden||demo)return;
    loadingQuota.add(key);
    const controller=new AbortController(),deadline=setTimeout(()=>controller.abort(),19000);
    try{
      const res=await fetch('/office/quota/'+key+'.json',{cache:'no-store',signal:controller.signal});
      if(!res.ok)throw Error();
      const q=await res.json();
      if(!quotaEpoch(q?.at)||!Array.isArray(q.rows)||!q.rows.length)throw Error();
      quotas.set(key,q);
    }catch(_){
      const prior=quotas.get(key);
      quotas.set(key,prior?.at?{...prior,stale:true}:{});
    }finally{
      clearTimeout(deadline);loadingQuota.delete(key);
      if(!document.hidden){quotaSummary(key);redrawBriefIfOpen();}
    }
  }
  function refreshQuota(){
    if(document.hidden||demo)return;
    for(const key of quotaKeys)fetchQuota(key);
  }
  function tickQuota(){
    if(document.hidden||demo)return;
    const t=serverTime();
    let changed=false;
    for(const key of quotaKeys){
      if(t>=quotaNext.get(key)){quotaSummary(key,t);changed=true;}
      else tickQuotaText($('quota-'+key),t);
    }
    if($('modal').open&&dialogId.startsWith('quota/'))tickQuotaText($('dlgBody'),t);
    if(changed)redrawBriefIfOpen();
  }
  for(const key of quotaKeys){
    $('quota-'+key).onclick=()=>quotaDetail(key);
    quotaSummary(key);
  }
  if(demo){walkthrough();return;}
  $('refresh').addEventListener('click',refreshQuota);
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden||demo)return;
    for(const key of quotaKeys)quotaSummary(key);
    redrawBriefIfOpen();
    refreshQuota();
  });
  refreshQuota();
  setInterval(tickQuota,1000);
  setInterval(refreshQuota,30000);


  let fetching=false;
  function warn(s){
    text($('notice'),s);$('notice').hidden=!s;
    $('sync').classList.toggle('fault',!!s);
  }
  async function refresh(event){
    if(fetching) return;
    fetching=true;
    if(!now||event?.type==='click')$('refresh').classList.add('busy');
    const abort=new AbortController();
    const timer=setTimeout(()=>abort.abort(),14000);
    try{
      const version=visibilityVersion;
      const [res,prefs]=await Promise.all([
        fetch('/office/data.json',{cache:'no-store',signal:abort.signal}),
        visibility(null,abort.signal)
      ]);
      const prefsChanged=!saving&&version===visibilityVersion&&
        (hidden.size!==prefs.size||Array.from(prefs).some(id=>!hidden.has(id)));
      if(prefsChanged)hidden=prefs;
      if(!res.ok) throw Error('unavailable');
      const data=await res.json();
      if(!Array.isArray(data.nodes)||!data.generatedAt) throw Error('invalid');
      const changed=organize(data);
      if(!document.hidden&&!data.warnings?.some(s=>s.includes('会话索引'))) trackVisit();
      // Idle polls still update clocks, notifications and any open dialog.
      // The room itself changes only with its input or the next relative label.
      if(changed||prefsChanged||now>=nextAge)render();
      else updateBoss();
      const warning=selectedTeam&&!pickedRoot?'该任务已隐藏或不在索引中。':'';
      if(!data.warnings?.length) watchReports();
      else showReport();
      if($('modal').open && dialogId){
        if(dialogId==='brief')drawBrief();
        else if(dialogId.startsWith('quota/')) quotaDetail(dialogId.slice(6));
        else if(dialogId==='hands'){ if($('hands').hidden) $('modal').close(); else handList(); }
        else if(dialogId==='hidden') hiddenDialog();
        else if(dialogId.startsWith('review/')) reviews(dialogId.slice(7));
        else if(nodes.has(dialogId)) details(dialogId);
        else modal('任务详情',empty('成员已离开当前视图。'));
      }
      warn([...(data.warnings||[]),warning].filter(Boolean).join(' '));
      text($('sync'),time(now));
      $('sync').title='上海时间 · 每 5 秒刷新';
    }catch{
      lastNodes=undefined;
      warn(now?'刷新失败，显示的是 '+time(now)+' 的记录。正在重试。':'暂时无法连接办公室，正在重试。');
      if(!now) document.querySelectorAll('.floor').forEach(el=>put(el,empty('等待连接')));
    }finally{
      clearTimeout(timer);
      fetching=false;$('refresh').classList.remove('busy');
    }
  }
  $('refresh').onclick=refresh;
  document.addEventListener('visibilitychange',()=>{
    document.body.classList.toggle('asleep',document.hidden);
    if(!document.hidden)refresh();
  });
  document.body.classList.toggle('asleep',document.hidden);
  fromURL();
  refresh();
  setInterval(()=>{ if(!document.hidden) refresh(); },5000);
})();
