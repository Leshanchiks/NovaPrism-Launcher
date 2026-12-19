(() => {
  const t=(ru,en)=>_isEn()?en:ru;
  const el=(tag,text='',cls='')=>{
    const n=document.createElement(tag);
    n.className=cls;
    n.textContent=text;
    return n;
  };
  const by=id=>document.getElementById(id);
  const inst=id=>state.instances.find(i=>i.id===id);
  const prefs=()=>state.settings||{};
  const fail=e=>showToast(String(e),'error');
  const btn=(label,fn,cls='btn btn-glass btn-sm')=>{
    const b=el('button',label,cls);
    b.onclick=async()=>{
      b.disabled=true;
      try{await fn(b);}catch(e){fail(e);}finally{b.disabled=false;}
    };
    return b;
  };
  const save=async patch=>{
    await api().save_settings(patch);
    Object.assign(state.settings,patch);
    layout();
  };
  const caption=s=>el('p',s,'muted');
  const dialog=el('dialog');
  dialog.id='lib-dialog';
  document.body.append(dialog);
  let epoch=0;
  dialog.onclose=()=>{if(dialog.open)return;epoch++;dialog.replaceChildren();};
  dialog.onclick=e=>{if(e.target===dialog)dialog.close();};
  function screen(name,back=search){
    const id=++epoch;
    const panel=el('section'), head=el('header'), body=el('div','','lib-body');
    if(back)head.append(btn('←',back));
    head.append(el('h2',name),btn('×',()=>dialog.close(),'modal-close'));
    panel.append(head,body);dialog.replaceChildren(panel);
    if(!dialog.open)dialog.showModal();
    body.current=()=>id===epoch&&dialog.open;
    return body;
  }
  function select(items,initial,fn){
    const s=el('select');
    items.forEach(([key,label])=>s.add(new Option(label,key)));
    if(initial!=null)s.value=initial;
    s.onchange=()=>fn(s.value);
    return s;
  }
  function choose(box,id,fn){
    if(!state.instances.length){box.append(caption(t('Сначала создай сборку','Create an instance first')));return false;}
    box.append(select(state.instances.map(i=>[i.id,i.name]),id,v=>fn(v).catch(fail)));
    return true;
  }
  const key=(id,name)=>JSON.stringify([id,name]);
  let index=[],indexedAt=0,indexPromise;
  function search(){
    const box=screen(t('Поиск и инструменты','Search and tools'),null);
    const input=el('input'),list=el('div','','lib-list');
    input.placeholder=t('Сборки, моды, миры, серверы и настройки','Instances, mods, worlds, servers and settings');
    box.append(input,list);
    const actions=[
      [t('Галерея скриншотов','Screenshot gallery'),()=>gallery()],
      [t('Поделиться сборкой · Markdown и QR','Share pack · Markdown and QR'),()=>share()],
      [t('Импорт по ссылке Modrinth','Import from Modrinth URL'),()=>share(undefined,true)],
      [t('Производительность и запуски','Performance and launches'),()=>performanceView()],
      [t('Снимки и восстановление','Snapshots and restore'),()=>snapshots()],
      [t('Главная страница и боковое меню','Home and sidebar'),customize],
      [t('Версии лаунчера и обновления','Versions and updates'),versions]
    ];
    const go=fn=>async()=>{dialog.close(); await fn();};
    const nav=[...document.querySelectorAll('.nav-item')].map(b=>[b.querySelector('span').textContent,go(()=>b.click())]);
    const settings=[...document.querySelectorAll('#view-settings .setting-title,#view-settings h3,#view-settings label:not(.switch)')].filter(l=>l.textContent.trim()).map(l=>[l.textContent.trim().slice(0,85),go(()=>{
      switchView('settings');l.scrollIntoView({block:'center'});l.control?.focus({preventScroll:true});
      l.classList.add('lib-hit');setTimeout(()=>l.classList.remove('lib-hit'),1800);
    })]);
    const instances=state.instances.map(i=>[i.name+' · '+i.mc_version+' '+i.loader,go(()=>openInstanceDetail(i.id))]);
    const types={mods:t('Мод','Mod'),worlds:t('Мир','World'),servers:t('Сервер','Server')};
    let cursor=0;
    function paint(){
      if(!box.current())return;
      const q=input.value.trim().toLowerCase();
      const rows=[...actions,...instances,...nav,...(q?settings:[])];
      if(q)for(const [iid,type,name,addr] of index){
        if(!inst(iid))continue;
        const label=types[type]+' · '+name+' '+(addr||'')+' — '+inst(iid).name;
        if(label.toLowerCase().includes(q))rows.push([label,go(async()=>{
          await openInstanceDetail(iid,type);
          if(type==="mods"){by("detail-mod-filter").value=name;renderDetailMods();return;}
          const target=[...document.querySelectorAll('#detail-tab-'+type+' .entity-row-card,#detail-tab-'+type+' .mod-row,#detail-tab-'+type+' tr')].find(n=>n.textContent.includes(name));
          if(target){target.scrollIntoView({block:'center'});target.classList.add('lib-hit');}
        })]);
      }
      const matches=rows.filter(([name])=>name.toLowerCase().includes(q)).slice(0,60);
      list.replaceChildren(...matches.map(([name,fn])=>btn(name,fn,'lib-result')));
      cursor=0;
      if(!matches.length)list.append(caption(indexPromise?'…':t('Ничего не найдено','No matches')));
      else list.firstChild.classList.add('chosen');
    }
    input.oninput=paint;
    input.onkeydown=e=>{
      const buttons=list.querySelectorAll('button');
      if(!buttons.length)return;
      if(e.key==='Enter')buttons[cursor].click();
      if(!['ArrowDown','ArrowUp'].includes(e.key))return;
      e.preventDefault();buttons[cursor].classList.remove('chosen');
      cursor=(cursor+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;
      buttons[cursor].classList.add('chosen');buttons[cursor].scrollIntoView({block:'nearest'});
    };
    if(Date.now()-indexedAt>30000&&!indexPromise){
      indexPromise=api().library_index().then(r=>{index=r;indexedAt=Date.now();}).catch(fail).finally(()=>indexPromise=null);
    }
    indexPromise?.then(paint);paint();input.focus();
  }
  by('lib-open').onclick=search;
  document.addEventListener('keydown',e=>{
    if(e.ctrlKey&&e.code==='KeyK'&&!e.altKey&&!e.shiftKey){
      e.preventDefault();
      if(dialog.open){dialog.close();return;}
      if(document.querySelector('.modal-backdrop:not(.hidden)'))return;
      search();
    }
  });
  function toggle(box,label,k){
    const l=el('label',label),input=el('input');input.type='checkbox';input.checked=!!prefs()[k];
    input.onchange=()=>save({[k]:input.checked}).catch(e=>{input.checked=!input.checked;fail(e);});
    l.append(input);box.append(l);
  }
  function customize(){
    const box=screen(t('Главная и меню','Home and navigation'));
    toggle(box,t('Минимализм · скрыть большую карточку','Minimal · hide hero card'),'minimal_home');
    toggle(box,t('Показывать время игры','Show playtime'),'nova_widgets');
    toggle(box,t('Скрывать избранные серверы','Hide pinned servers'),'hide_pins');
    toggle(box,t('Экономить ресурсы во время игры','Reduce animations in game'),'nova_eco');
    box.append(caption(t('Перетащи разделы мышью или используй стрелки','Drag sections or use the arrows')));
    const group=el('div');box.append(group);
    let order=[...document.querySelectorAll('.nav-item')].map(n=>n.dataset.view),from;
    function draw(){
      group.replaceChildren();
      order.forEach((name,i)=>{
        const row=el('div','','lib-row');
        row.append(el('span','⠿  '+document.querySelector('[data-view="'+name+'"] span').textContent));
        const move=(a,b)=>{if(b<0||b>=order.length||a===b)return;order.splice(b,0,order.splice(a,1)[0]);draw();};
        row.append(btn('↑',()=>move(i,i-1)),btn('↓',()=>move(i,i+1)));
        row.draggable=true;row.ondragstart=()=>from=i;row.ondragover=e=>e.preventDefault();
        row.ondrop=e=>{e.preventDefault();if(Number.isInteger(from))move(from,i);from=null;};
        group.append(row);
      });
    }
    draw();box.append(btn(t('Сохранить порядок','Save order'),async()=>{await save({nav_order:order});dialog.close();},'btn btn-primary'));
  }
  function layout(){
    const nav=document.querySelector('.nav-list');
    for(const id of prefs().nav_order||[]){
      const n=[...nav.children].find(n=>n.dataset.view===id);if(n)nav.append(n);
    }
    document.body.classList.toggle('lib-minimal',!!prefs().minimal_home);
    window.novaCenterMode?.();
    const pins=by('lib-pins');pins.replaceChildren();
    if(prefs().hide_pins)return;
    for(const s of prefs().pinned_servers||[]){
      if(!inst(s.id))continue;
      const b=btn('★ '+s.name,()=>playInstance(s.id,'',s.ip));
      b.title=inst(s.id).name+' · '+s.ip;
      pins.append(b);
    }
  }
  window.libraryServers=(box,owner,servers)=>queueMicrotask(()=>{
    [...box.querySelectorAll('.entity-row-card')].forEach((row,k)=>{
      const server=servers[k],version=server.ping?.version||'';
      const match=state.instances.find(i=>version.split(/[^0-9.]+/).includes(i.mc_version));
      const pin=btn('',async()=>{
        const all=prefs().pinned_servers||[];
        const rest=all.filter(x=>x.ip!==server.ip);
        if(rest.length===all.length)rest.push({ip:server.ip,name:server.name,id:owner});
        await save({pinned_servers:rest});sync();
      });
      function sync(){pin.textContent=(prefs().pinned_servers||[]).some(x=>x.ip===server.ip)?'★':'☆';pin.title=t('На главной','Pin to home');}
      sync();row.querySelector('.header-actions').prepend(pin);
      if(version)row.querySelector('.entity-meta').append(caption(version));
      if(match&&match.id!==owner&&!version.split(/[^0-9.]+/).includes(inst(owner)?.mc_version)){
        row.querySelector('.entity-meta').append(btn(t('Войти через ','Join with ')+match.name,()=>{
          closeModal('modal-instance-detail');playInstance(match.id,'',server.ip);
        }));
      }
    });
  });
  async function snapshots(id=state.instances[0]?.id){
    const box=screen(t('Снимки сборок','Snapshots'));
    toggle(box,t('Перед изменениями модов · 3 автоснимка на сборку','Before mod edits · 3 automatic snapshots per instance'),'auto_points');
    box.append(caption(t('Копируются моды и конфигурация. Миры сохраняются отдельно.','Includes mods and configuration. Worlds are backed up separately.')));
    if(!choose(box,id,snapshots))return;
    box.append(caption(t('✓ Имена активных модов совпали с последней успешной сессией.','✓ Active mod filenames match the last successful session.')));
    box.append(btn(t('Управление снимками','Manage snapshots'),async()=>{
      dialog.close();await openInstanceDetail(id);by('btn-open-snapshots').click();
    }));
    for(const s of await api().list_instance_snapshots(id)){
      box.append(btn((s.automatic?'↻ ':'')+s.label+' · '+new Date(s.created_at*1000).toLocaleString(),()=>diff(id,s.filename,()=>snapshots(id))));
    }
  }
  async function diff(id,name,back){
    const box=screen(t('Изменения с момента снимка','Changes since snapshot'),back);
    const data=await api().library_diff(id,name);
    box.append(caption(t('Сравнение имён файлов модов и их состояния','Mod filenames and enabled status')));
    for(const [label,list] of [[t('Добавлено','Added'),data.added],[t('Убрано','Removed'),data.removed]]){
      box.append(el('h3',label+' · '+list.length));list.forEach(x=>box.append(caption(x)));
    }
  }
  window.librarySnapshots=(box,id,items)=>queueMicrotask(()=>{
    box.querySelectorAll('.mig-row .header-actions').forEach((node,k)=>node.prepend(btn(t('Сравнить','Compare'),()=>diff(id,items[k].filename,null))));
  });

  const favorite=(id,s)=>(prefs().shot_stars||[]).includes(key(id,s.filename));
  function photoActions(id,s,refresh){
    const group=el('div','','lib-row');
    const star=btn(favorite(id,s)?'★':'☆',async b=>{
      const set=new Set(prefs().shot_stars||[]),k=key(id,s.filename);
      if(set.has(k))set.delete(k);else set.add(k);
      await save({shot_stars:[...set]});b.textContent=favorite(id,s)?'★':'☆';refresh?.();
    });
    star.title=t('Избранное','Favorite');
    group.append(star,btn(t('На фон','Wallpaper'),async()=>{
      const saved=await api().library_background(id,s.filename);applySettingsToUI(saved);showToast(t('Фон изменён','Wallpaper updated'),'success');
    }));
    return group;
  }
  window.libraryShot=(id,s)=>{
    const parent=by('modal-screenshot-view').querySelector('.modal-footer');
    parent.querySelector('.lib-row')?.remove();
    parent.prepend(photoActions(id,s));
  };
  let photos=[],album='',sort='new',stars=false;
  async function gallery(){
    const box=screen(t('Галерея','Gallery'));
    const bar=el('div','','lib-row'),grid=el('div','','lib-photos');
    box.append(bar,grid);
    const all=[];
    function draw(){
      photos=all.filter(s=>(!album||s.id===album)&&(!stars||favorite(s.id,s)));
      photos.sort((a,b)=>(b.created_at-a.created_at)*(sort==='old'?-1:1));
      grid.replaceChildren();
      photos.forEach((s,i)=>{
        const b=btn('',()=>viewer(i),'lib-thumb'),img=el('img');
        img.loading='lazy';img.alt=s.filename;img.src=s.url;
        b.append(img,caption((favorite(s.id,s)?'★ ':'')+inst(s.id)?.name+' · '+new Date(s.created_at*1000).toLocaleDateString()));
        grid.append(b);
      });
      if(!photos.length)grid.append(caption(t('Нет скриншотов','No screenshots')));
    }
    bar.append(select([['',t('Все сборки','All instances')],...state.instances.map(i=>[i.id,i.name])],album,v=>{album=v;draw();}),
      select([['new',t('Сначала новые','Newest')],['old',t('Сначала старые','Oldest')]],sort,v=>{sort=v;draw();}),
      btn(stars?'★':'☆',b=>{stars=!stars;b.textContent=stars?'★':'☆';draw();}));
    grid.append(caption('…'));
    for(const i of state.instances){
      if(!box.current())return;
      const items=await api().library_screenshots(i.id);
      for(const s of items)all.push({...s,id:i.id});
    }
    draw();
    function viewer(i){
      const s=photos[i],pane=screen(s.filename,()=>gallery().catch(fail)),img=el('img','','lib-photo');
      img.src=s.url;img.alt=s.filename;
      img.onclick=()=>img.requestFullscreen?.().catch(fail);
      const actions=photoActions(s.id,s);
      actions.prepend(btn('←',()=>viewer((i+photos.length-1)%photos.length)));
      actions.append(btn('→',()=>viewer((i+1)%photos.length)),btn('⛶',()=>img.click()));
      pane.append(img,actions);
    }
  }
  async function share(id=state.instances[0]?.id,importOnly=false){
    const box=screen(importOnly?t('Импорт по ссылке','Import from URL'):t('Обмен сборками','Share packs'));
    const url=el('input'),qr=el('div','','lib-qr'),bar=el('div','','lib-row');
    url.placeholder='https://cdn.modrinth.com/…/pack.mrpack';
    url.oninput=()=>qr.replaceChildren();
    bar.append(btn(t('Создать QR','Create QR'),async()=>{
      const img=el('img');img.alt='QR';img.src=await api().library_qr(url.value.trim());qr.replaceChildren(img);
    }),btn(t('Импортировать','Import'),async()=>{
      const link=url.value.trim();
      if(!link||!confirm(t('Создать новую сборку из этого источника?','Import a new instance from this source?')+'\n'+link))return;
      dialog.close();switchView('instances');const result=await api().import_pack_link(link);
      if(result)showToast(result.name,'success');
    }));
    box.append(caption(t('Прямая ссылка на опубликованный файл Modrinth. Импортируй только знакомые сборки.','Direct link to a published Modrinth file. Import only trusted packs.')),url,bar,qr);
    if(importOnly){url.focus();return;}
    if(!choose(box,id,share))return;
    const i=inst(id),card=el('div','','lib-pack');
    card.append(el('h2',i.name),el('p','Minecraft '+i.mc_version+' · '+i.loader+' · '+(i.mods_total||0)+' '+t('модов','mods')));
    const canvas=el('canvas');canvas.width=1080;canvas.height=540;
    const c=canvas.getContext('2d'),g=c.createLinearGradient(0,0,1080,540);
    g.addColorStop(0,'#101524');g.addColorStop(1,'#095755');c.fillStyle=g;c.fillRect(0,0,1080,540);
    c.fillStyle='#63efd1';c.font='bold 30px Segoe UI';c.fillText('NovaPrism   /   Minecraft',60,85);
    c.fillStyle='white';c.font='bold 72px Segoe UI';c.fillText(i.name,60,286,960);
    c.font='36px Segoe UI';c.fillText(card.lastChild.textContent,60,382,960);
    const actions=el('div','','lib-row');
    actions.append(btn('PNG',()=>api().library_export(id,canvas.toDataURL('image/png'))),
      btn('Markdown',()=>api().library_export(id,'')),btn('.mrpack',()=>api().pick_and_export_mrpack(id)));
    box.append(card,actions);
  }
  async function performanceView(id=state.instances[0]?.id){
    const box=screen(t('Производительность','Performance'));
    if(!choose(box,id,performanceView))return;
    const content=el('div','','lib-body');box.append(content);
    async function draw(){
      if(!box.current())return;
      const {history,live,average,comparisons=[]}=await api().library_performance(id);
      if(!box.current())return;
      content.replaceChildren();
      const data=live.pid?live:history.at(-1);
      if(!data){content.append(caption(t('Данные появятся после запуска игры','Launch to start tracking')));return;}
      content.append(el('h3',(live.pid?t('Сейчас','Live'):t('Последняя сессия','Last session'))+' · '+t('пик памяти ','peak memory ')+(data.peak||'—')+' MB'));
      const graph=el('div','','lib-graph');
      for(const mb of data.samples){
        const col=el('i');col.style.height=Math.max(2,100*mb/Math.max(...data.samples,1))+'%';col.title=mb+' MB';graph.append(col);
      }
      content.append(graph,caption(t('Память процесса Java каждые 5 секунд, последние 10 минут.','Java process memory every 5 seconds, last 10 minutes.')));
      if(average)content.append(el('h3',t('До запуска рендера в среднем ','Average to renderer ')+formatDuration(average)));
      if(data.peak>inst(id).ram_mb)content.append(caption(t('Память процесса включает данные вне кучи Java. Сверь свободную память в Центре управления.','Process memory includes non-heap data. Check system memory in Control Center.')));
      const comparisonsBox=el('details');
      comparisonsBox.append(el('summary',t('Сравнение запусков по модам','Compare runs by mod')));
      comparisonsBox.append(caption(t('Сравниваются соседние успешные запуски с одной версией и лимитом памяти, где изменился один мод. Разница пиков зависит также от мира и времени игры.','Consecutive successful runs with one mod changed, same version and memory limit. World and session length can also affect peak memory.')));
      if(!comparisons.length)comparisonsBox.append(caption(t('Пока нет подходящих пар запусков','No matching pairs yet')));
      for(const x of comparisons)comparisonsBox.append(caption(x.name+' · '+(x.delta>0?'+':'')+x.delta+' MB · ×'+x.pairs));
      content.append(comparisonsBox);
      history.slice().reverse().forEach(r=>content.append(caption(new Date(r.end*1000).toLocaleString()+' · '+r.peak+' MB · '+t('подготовка ','prep ')+r.prepare+' s · '+t('рендер ','renderer ')+(r.ready?r.ready+' s':'—')+' · '+t('код ','exit ')+r.code)));
      if(live.pid)setTimeout(()=>draw().catch(fail),5000);
    }
    await draw();
  }
  let sampledAt=0,stageId,stage;
  window.libraryStage=(id,node)=>{
    if(document.hidden)return;
    if(stageId!==id){stage=null;sampledAt=0;stageId=id;}
    if(Date.now()-sampledAt>4500){
      sampledAt=Date.now();
      const request=stage?.live?.pid?api().library_status(id).then(live=>({live,average:stage?.average})):api().library_performance(id);
      request.then(r=>{if(stageId===id)stage=r;}).catch(()=>{stage=null;});
    }
    const r=stage?.live;
    if(!r?.pid||r.ready||r.elapsed>300)return;
    let label=t('Запуск Java','Starting Java');
    if(r.idle>90)label=t('Нет новых строк журнала','No new logs')+' · '+formatDuration(r.idle);
    else if(stage.average>r.elapsed)label+=' · ≈ '+formatDuration(stage.average-r.elapsed);
    node.textContent=label+' · '+(inst(id)?.name||'Minecraft');
  };
  async function versions(){
    const box=screen(t('Версии лаунчера','Launcher versions'),by('modal-app-update').classList.contains('hidden')?search:null);
    box.append(select([['stable',t('Стабильные','Stable')],['preview',t('Включая предварительные','Include prereleases')]],prefs().release_channel||'stable',v=>{
      save({release_channel:v}).then(()=>checkAppUpdates(false)).catch(fail);
    }));
    const status=caption(t('Получение списка GitHub…','Loading GitHub releases…'));box.append(status);
    let rows;
    try{rows=await api().library_releases();}catch(e){status.textContent=String(e);return;}
    status.textContent=t('Установлена версия ','Installed version ')+state.appVersion;
    for(const r of rows){
      const section=el('details'),summary=el('summary',r.tag+(r.preview?' · Beta':''));
      section.open=r.tag.replace(/^v/i,'')===state.appVersion;
      section.append(summary,el('pre',r.notes));
      if(r.older)section.append(btn(t('Вернуться к ','Roll back to ')+r.tag,async()=>{
        if(state.runningInstances.length||state.launchingInstances.length||state.updateDownloading)throw Error(t('Останови игру','Stop the game'));
        if(!confirm(t('Установить старую версию? Сохрани копию данных перед откатом.','Install older version? Back up your data first.')+' '+r.tag))return;
        dialog.close();openAppUpdateModal();
        const old=state.updateInfo;
        state.updateInfo={...old,tag_name:r.tag,latest_version:r.tag,update_available:true};
        try{await startAppUpdate();}finally{state.updateInfo=old;}
      }));
      box.append(section);
    }
  }
  by('lib-versions').onclick=()=>versions().catch(fail);
  const paused=new WeakSet();
  function visibility(){
    const hidden=document.hidden;
    document.body.classList.toggle('lib-hidden',hidden);
    for(const video of document.querySelectorAll('video')){
      const inactive=hidden||video.closest('.view:not(.active),.modal-backdrop.hidden')||document.body.classList.contains('nc-eco');
      if(inactive&&!video.paused){paused.add(video);video.pause();}
      else if(!inactive&&paused.has(video)){paused.delete(video);if(video.autoplay||video.matches(':hover'))video.play().catch(()=>{});}
    }
  }
  window.libraryChanged=()=>{
    indexedAt=0;
    if(!state.runningInstances?.includes(stageId)){stageId=null;stage=null;}
    layout();
  };
  window.libraryVisibility=visibility;
  document.addEventListener('visibilitychange',visibility);
  document.addEventListener('play',visibility,true);
  new MutationObserver(visibility).observe(document.body,{attributes:true,attributeFilter:['class']});
  window.libraryReady=()=>{
    layout();visibility();
    by('lib-open').title=t('Поиск и инструменты','Search and tools');
    by('lib-versions').textContent=t('История версий','Version history');
    const last=prefs().library_version;
    if(last!==state.appVersion){
      save({library_version:state.appVersion}).catch(fail);
      if(last){
        Promise.resolve(window.__splashDonePromise).then(async()=>{
          const rows=await api().library_releases();
          const release=rows.find(x=>x.tag.replace(/^v/i,'')===state.appVersion);
          if(!release?.notes||dialog.open||document.querySelector('.modal-backdrop:not(.hidden)'))return;
          const box=screen(t('Что нового · ','What’s new · ')+state.appVersion,null);
          box.append(el('pre',release.notes),btn(t('Понятно','Close'),()=>dialog.close()));
        }).catch(()=>{});
      }
    }
  };
})();



