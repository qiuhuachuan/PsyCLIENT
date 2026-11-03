const { createApp, ref, computed, nextTick, onMounted } = Vue;
createApp({
  setup() {
    const profiles=ref([]), sessions=ref([]), config=ref({trajectories:[],live_available:false});
    const session=ref(null), profile=ref(null), view=ref('room'), detailTab=ref('profile');
    const library=ref(false), fullProfile=ref(false), search=ref(''), mode=ref('demo'), trajectory=ref('1');
    const busy=ref(false), creating=ref(false), savingNotes=ref(false), error=ref(''), toast=ref('');
    const draft=ref(''), notes=ref(''), savedNotes=ref(''), notesHint=ref(''), showLabels=ref(false), input=ref(null), messageList=ref(null);
    let toastTimer;
    const drafts = new Map();
    const starters=['你好，今天是什么让你想来聊一聊？','我们可以按照你觉得舒服的节奏慢慢来。'];
    const turns=computed(()=>Math.floor((session.value?.messages.length||0)/2));
    const filteredProfiles=computed(()=>profiles.value.filter(p=>[p.name,p.occupation,p.summary,p.age].join(' ').includes(search.value.trim())));
    async function api(path,options={}) {
      const response=await fetch('/api'+path,{...options,headers:{'Content-Type':'application/json',...options.headers}});
      const body=await response.json().catch(()=>({}));
      if(!response.ok) throw new Error(typeof body.detail==='string'?body.detail:'请求未能完成，请检查输入后重试。');
      return body;
    }
    function notify(text){toast.value=text;clearTimeout(toastTimer);toastTimer=setTimeout(()=>toast.value='',3000);}
    function date(value){return new Date(value).toLocaleDateString('zh-CN',{month:'long',day:'numeric'});}
    function time(value){return new Date(value).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'});}
    async function scroll(){await nextTick();if(messageList.value)messageList.value.scrollTop=messageList.value.scrollHeight;}
    function focusInput(){nextTick(()=>input.value?.focus());}
    async function refresh(){sessions.value=await api('/sessions');}
    async function persistNotes(){
      if(session.value && notes.value!==savedNotes.value){
        const pendingNotes=notes.value;
        await api('/sessions/'+session.value.id,{method:'PATCH',body:JSON.stringify({notes:pendingNotes})});
        savedNotes.value=pendingNotes;
      }
    }
    async function selectSession(s){
      const p=await api('/profiles/'+encodeURIComponent(s.profile_id));
      if(session.value)drafts.set(session.value.id,draft.value);
      session.value=s;profile.value=p;notes.value=s.notes;savedNotes.value=s.notes;notesHint.value='';draft.value=drafts.get(s.id)||'';view.value='room';
      localStorage.setItem('psyclient-session',s.id);await scroll();
    }
    async function openSession(id){if(busy.value||creating.value||savingNotes.value)return;error.value='';try{await persistNotes();await selectSession(await api('/sessions/'+id));}catch(e){error.value=e.message;}}
    function openLibrary(){library.value=true;search.value='';}
    async function startSession(p){
      if(creating.value||busy.value)return;creating.value=true;error.value='';
      try{await persistNotes();const s=await api('/sessions',{method:'POST',body:JSON.stringify({profile_id:p.id,trajectory_id:trajectory.value,mode:mode.value})});await selectSession(s);await refresh();library.value=false;focusInput();}
      catch(e){error.value=e.message;library.value=false;}finally{creating.value=false;}
    }
    function onEnter(event){if(event.isComposing)return;event.preventDefault();send();}
    async function send(){
      if(!session.value||busy.value||savingNotes.value||!draft.value.trim()||session.value.status!=='active')return;
      busy.value=true;error.value='';const text=draft.value.trim();await scroll();
      try{await persistNotes();session.value=await api('/sessions/'+session.value.id+'/messages',{method:'POST',body:JSON.stringify({content:text})});draft.value='';await refresh();}
      catch(e){error.value=e.message;}finally{busy.value=false;await scroll();focusInput();}
    }
    async function saveNotes(){savingNotes.value=true;try{await persistNotes();notesHint.value='已保存 '+time(new Date());notify('练习笔记已保存');}catch(e){error.value=e.message;}finally{savingNotes.value=false;}}
    async function toggleStatus(){if(busy.value)return;try{await persistNotes();session.value=await api('/sessions/'+session.value.id,{method:'PATCH',body:JSON.stringify({status:session.value.status==='active'?'completed':'active'})});await refresh();}catch(e){error.value=e.message;}}
    async function exportSession(){try{await persistNotes();const s=await api('/sessions/'+session.value.id);const url=URL.createObjectURL(new Blob([JSON.stringify(s,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='PsyCLIENT-'+s.profile_name+'-'+s.id.slice(0,8)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){error.value=e.message;}}
    async function showHistory(){try{await persistNotes();await refresh();view.value='history';}catch(e){error.value=e.message;}}
    onMounted(async()=>{try{[profiles.value,config.value]=await Promise.all([api('/profiles'),api('/config')]);mode.value=config.value.live_available?'live':'demo';trajectory.value=config.value.trajectories[0]||'1';await refresh();const last=localStorage.getItem('psyclient-session');if(last&&sessions.value.some(s=>s.id===last))await openSession(last);}catch(e){error.value='加载失败：'+e.message;}});
    window.addEventListener('beforeunload',e=>{if(notes.value!==savedNotes.value||busy.value||draft.value.trim()){e.preventDefault();e.returnValue='';}});
    return {profiles,sessions,config,session,profile,view,detailTab,library,fullProfile,search,mode,trajectory,busy,creating,savingNotes,error,toast,draft,notes,notesHint,showLabels,input,messageList,starters,turns,filteredProfiles,date,time,focusInput,openSession,openLibrary,startSession,onEnter,send,saveNotes,toggleStatus,exportSession,showHistory};
  }
}).mount('#app');
