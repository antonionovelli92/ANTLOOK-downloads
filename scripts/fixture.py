#!/usr/bin/env python3
"""Runs only on an ephemeral Actions emulator with a synthetic mailbox."""
import os,subprocess,re,json,time,sys,xml.etree.ElementTree as ET
from pathlib import Path
assert os.getenv('GITHUB_ACTIONS')=='true'
def adb(*args,**kw):
    return subprocess.check_output(['adb',*map(str,args)],timeout=45,**kw).decode().strip()
def sh(*args):return adb('shell',*args)
pkg='it.antlook.app'
assert sh('getprop','ro.kernel.qemu')=='1' and adb('get-serialno').startswith('emulator-')
a=sh('cmd','package','resolve-activity','--brief',pkg).splitlines()[-1]
assert a.startswith(pkg+'/')
d=Path('reports')
d.mkdir(exist_ok=True)
def record(msg):
    print(msg,flush=True)
    with (d/'flow.txt').open('a') as f:f.write(msg+'\n')
def stop():sh('am','force-stop',pkg)
def launch():sh('am','start','-W','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-n',a);time.sleep(4)
def screen(n,delay=1):
    time.sleep(delay)
    for attempt in range(3):
        try:
            assert 'dumped' in sh('uiautomator','dump','/sdcard/state.xml')
            xml=adb('exec-out','cat','/sdcard/state.xml')
            (d/(n+'.xml')).write_text(xml)
            root=ET.fromstring(xml)
            # Ignore only the emulator launcher's own startup dialog. An application ANR must fail.
            if any(n.get('package')=='android' and n.get('text','').startswith('Pixel Launcher isn') for n in root.iter('node')):
                wait=find(root,'^Wait$')
                if wait is not None:
                    record('Emulator launcher blocked the screen. Waiting for launcher.')
                    sh('input','tap',*xy(wait))
                    time.sleep(3)
                    continue
            sh('screencap','-p','/sdcard/flow.png')
            adb('pull','/sdcard/flow.png',str(d/(n+'.png')))
            record(n+' '+str([x.get('text')[:40] for x in root.iter('node') if x.get('text')][:10]))
            return root
        except (AssertionError,ET.ParseError):time.sleep(1)
        except subprocess.CalledProcessError as e:
            if 'uiautomator' not in e.cmd or attempt==2:raise
            record('UI automation interrupted during '+n)
            time.sleep(2)
    raise RuntimeError(n+' View hierarchy unavailable')
def find(root,pattern):
    return next((x for x in root.iter('node') if any(re.search(pattern,x.get(k,''),re.I) for k in ('resource-id','text','content-desc'))),None)
def xy(node):
    x,y,r,b=map(int,re.findall(r'\d+',node.get('bounds')))
    return (x+r)//2,(y+b)//2
def check_compose_edges(root):
    bar=find(root,':id/toolbar$')
    x0,_,x1,_=map(int,re.findall(r'\d+',find(root,':id/coordinator_layout$').get('bounds')))
    nav,send=[xy(find(root,k)) for k in ('^Cancel$',':id/send$')]
    left=nav[0]-x0
    right=x1-send[0]
    print('COMPOSE MARGINS',left,right,nav,send,flush=True)
    assert abs(left-right)<=1, (left,right)
    assert max(nav[1],send[1])-min(nav[1],send[1])<=1
    assert find(bar,'^More options$') is None
    tools=[xy(find(root,':id/mail_'+k+'_tool$')) for k in ('text','attach','more')]
    assert len({y for x,y in tools})==1 and tools[-1][1]>send[1]
    assert x1-tools[-1][0] >= 72
    assert tools[0][0]-x0>=64
    assert left>=96
    print('COMPOSE EDGES PASS',flush=True)
def tap(root,pattern):
    node=find(root,pattern)
    assert node is not None, pattern
    sh('input','tap',*xy(node))
def resize(w,h,night):
    sh('wm','size',str(w)+'x'+str(h));sh('wm','density',440);sh('cmd','uimode','night',night);time.sleep(3)
def focus_subject(tree,name):
    # The IME resize can finish after the first hierarchy dump on a cold boot.
    for i in range(3):
        tap(tree,':id/subject$')
        tree=screen(name+'-focus-'+str(i),1)
        if find(tree,':id/subject$').get('focused')=='true':
            return tree
    raise AssertionError('Cannot focus subject after keyboard resize')
def minimize(tree):
    assert find(tree,':id/mail_minimize_tool$') is None
    x,y=xy(find(tree,':id/toolbar$'))
    sh('input','swipe',x,y-60,x,y+355,520)
def test():
    resize(1248,1972,'no')
    launch()
    stop()
    # Android can restart adbd before returning its acknowledgement on a cold emulator.
    for attempt in range(3):
        try:
            adb('wait-for-device')
            if sh('id','-u')=='0':break
            adb('root')
            adb('wait-for-device')
            if sh('id','-u')=='0':break
        except subprocess.CalledProcessError:
            if attempt==2:raise
        time.sleep(2)
    assert sh('id','-u')=='0'
    adb('reverse','tcp:1143','tcp:1143')
    adb('reverse','tcp:1025','tcp:1025')
    sh('pm','grant',pkg,'android.permission.POST_NOTIFICATIONS')
    stop()
    db='/data/data/'+pkg+'/databases/'
    uid='88ed0440-9bb4-4c96-8e98-1cadaf15000a'
    def sql(name,s):
        return adb('shell','sqlite3',db+name,input=('.bail on\n'+s+'\n').encode())
    def prefs(p):
        sql('preferences_storage','BEGIN;\n'+''.join("INSERT OR REPLACE INTO preferences_storage(primkey,value) VALUES ('%s','%s');\n"%(k if k=='accountUuids' else uid+'.'+k,v) for k,v in p.items())+'COMMIT;')
    assert not sql('preferences_storage',"SELECT value FROM preferences_storage WHERE primkey='accountUuids';")
    def server(protocol,port):
        return json.dumps(dict(type=protocol,host='127.0.0.1',port=port,connectionSecurity='NONE',authenticationType='PLAIN',username='prova@example.test',password='fixture',clientCertificateAlias=None))
    prefs({'accountUuids':uid,'description':'Posta di prova','email.0':'prova@example.test','name.0':'Ada','description.0':'Ada','accountNumber':0,'incomingServerSettings':server('imap',1143),'outgoingServerSettings':server('smtp',1025),'enabled':'true','displayCount':50,'automaticCheckIntervalMinutes':15})
    sh('logcat','-c')
    if 'upgrade' in sys.argv:
        prefs({'ringtone':'content://settings/system/notification_sound','ring':'true','notifyNewMail':'true'})
    name=uid+'.db'
    assert sql('preferences_storage',"SELECT value FROM preferences_storage WHERE primkey='accountUuids';")==uid
    for attempt in range(2):
        launch()
        screen('first' if attempt==0 else 'first-restart',3)
        ready=sh('if test -f '+db+name+'; then echo ready; fi')
        stop()
        if ready=='ready':break
        assert sql('preferences_storage',"SELECT value FROM preferences_storage WHERE primkey='accountUuids';")==uid
        record('Synthetic mailbox present. Waiting for the first cold start.')
        time.sleep(2)
    assert sh('test -f '+db+name+' && echo ok')=='ok'
    record(sql(name,'SELECT id,type,name FROM folders;'))
    folderIds={}
    for i,typ in enumerate(['inbox','drafts','sent','trash','archive','spam']):
        path={'inbox':'INBOX','spam':'Junk'}.get(typ,typ.title())
        sql(name,"INSERT INTO folders (id,account_id,name,server_id,type,local_only,visible_limit,integrate,top_group,sync_enabled,visible,notifications_enabled) SELECT %d,'%s','%s','%s','%s',0,50,1,1,1,1,1 WHERE NOT EXISTS (SELECT 1 FROM folders WHERE server_id='%s');"%(100+i,uid,path,path,typ,path))
        folderIds[typ+'FolderId']=int(sql(name,"SELECT id FROM folders WHERE server_id='%s' LIMIT 1;"%path))
    folderIds['autoExpandFolderId']=folderIds['inboxFolderId']
    prefs(folderIds)
    launch()
    root=screen('closed-inbox',3)
    if find(root,'Programma numero') is None:
        sh('input','swipe',510,500,510,1650,650)
        root=screen('closed-sync',9)
    assert find(root,'Programma numero') is not None,'No test mail'
    record('IMAP PASS')
    if 'upgrade' in sys.argv:
        def channel_has(uri):
            lines=sh('dumpsys','notification','--noredact').splitlines()
            return any('messages_channel_'+uid in l and 'NotificationChannel{' in l and uri in l and 'mDeleted=true' not in l for l in lines)
        old='content://settings/system/notification_sound'
        new='android.resource://it.antlook.app/raw/antlook_arrival'
        assert channel_has(old),'Expected previous Android sound'
        stop()
        assert 'Success' in adb('install','-r','antlook.apk')
        launch()
        updated=screen('after-update')
        assert find(updated,'Programma numero') is not None
        assert channel_has(old),'Account sound changed during upgrade'
        record('EXISTING SOUND AND MAIL RETAINED PASS')
        def settings():
            sh('am','start','-W','-n',pkg+'/com.fsck.k9.ui.settings.account.AccountSettingsActivity','--es','accountUuid',uid,'--es','startScreen','notifications')
        settings()
        tree=screen('settings-sound',2)
        tap(tree,'^New mail ringtone$')
        menu=screen('sound-picker')
        tap(menu,'Mail arrival .* Chime')
        screen('sound-selected',2)
        sh('input','keyevent',4)
        time.sleep(4)
        assert channel_has(new),'Android channel did not change'
        stop()
        launch()
        settings()
        selected=screen('after-restart',2)
        assert find(selected,'Mail arrival .* Chime') is not None and channel_has(new)
        record('CHIME PICKER AND RESTART PASS')
        sh('am','start','-W','-n',pkg+'/com.fsck.k9.ui.settings.general.GeneralSettingsActivity')
        tools=screen('general-sound',2)
        tap(tools,'^Sent mail sound$')
        screen('sent-disabled')
        assert 'value="false"' in sh('cat','/data/data/'+pkg+'/shared_prefs/mail-sounds.xml')
        tap(tools,'^Sent mail sound$')
        time.sleep(1)
        assert 'value="true"' in sh('cat','/data/data/'+pkg+'/shared_prefs/mail-sounds.xml')
        record('SENT SOUND SWITCH PASS')
        return
    # Only inspect the synthetic account in this disposable emulator.
    channels=sh('dumpsys','notification','--noredact')
    channel=[line for line in channels.splitlines() if 'messages_channel_'+uid in line and 'NotificationChannel{' in line]
    assert any('android.resource://it.antlook.app/raw/antlook_arrival' in line for line in channel), 'Arrival chime missing from new account'
    record('DEFAULT MAIL SOUND PASS')
    assert all(find(root,'^'+name+'$') is not None for name in ['Netflix','Samsung','NBA']), 'Missing branded senders'
    assert find(root,'lid=example|cid=sport') is None, 'Tracking shown in mailbox'
    record('SENDERS PASS')
    assert find(root,'═════') is None
    if 'organize' in sys.argv:
        tap(root,'Programma numero 00')
        message=screen('subscription',4)
        tap(message,'^Unsubscribe$')
        confirmation=screen('confirmation')
        assert find(confirmation,'newsletter.example.test') is not None, 'Missing confirmation host'
        tap(confirmation,'^Cancel$')
        time.sleep(1)
        sh('input','keyevent','BACK')
        root=screen('after-news',2)
        assert not Path('/tmp/fixture-message').exists()
        record('NEWSLETTER CONFIRMATION AND CANCEL PASS')
        y=xy(find(root,'Programma numero 00'))[1]
        sh('input','swipe',175,y,539,y,430)
        screen('reminder-swipe')
        sh('input','tap',334,y)
        shortcuts=screen('reminder-actions')
        tap(shortcuts,'Tra un|In an hour|1 hour')
        time.sleep(2)
        stop()
        launch()
        root=screen('relaunched')
        tap(root,'^Navigate up$')
        drawer=screen('drawer')
        tap(drawer,'^Reminders$')
        pending=screen('pending',3)
        assert find(pending,'Upcoming') is not None
        tap(pending,'Programma numero 00')
        reopened=screen('reopened',3)
        assert find(reopened,'^Unsubscribe$') is not None
        record('REMINDER PERSISTENCE AND OPEN PASS')
        sh('input','keyevent','BACK')
        root=screen('after-reopen',2)
        tap(root,'^Navigate up$')
        drawer=screen('drawer-again')
        tap(drawer,'^Reminders$')
        pending=screen('pending-again',2)
        tap(pending,'^Edit reminder$')
        edit=screen('reminder-popup')
        tap(edit,'^Remove reminder$')
        empty=screen('reminder-empty')
        assert find(empty,'^No reminders$') is not None
        record('REMINDER REMOVE PASS')
        sh('input','keyevent','BACK')
        root=screen('after-removal')
        tap(root,'^Navigate up$')
        drawer=screen('drawer-photo')
        assert find(drawer,'^Profile photo$') is None
        tap(drawer,'^Settings$')
        settings=screen('list-settings',2)
        tap(settings,'^Sender photos in list$')
        disabled=screen('compact-setting')
        assert find(disabled,':id/mail_show_portraits
        sh('input','keyevent','BACK')
        time.sleep(2)
        stop()
        launch()
        compact=screen('compact-list',3)
        assert find(compact,'Programma numero 00') is not None
        assert find(compact,':id/contact_picture$') is None
        assert find(compact,':id/contact_picture_click_area$') is None
        record('COMPACT LIST AFTER RESTART PASS')
        tap(compact,'^Navigate up$')
        drawer=screen('compact-drawer')
        tap(drawer,'^Settings$')
        settings=screen('list-settings-again',2)
        tap(settings,'^Sender photos in list$')
        settings=screen('list-photos-on')
        assert find(settings,':id/mail_show_portraits
        tap(settings,'^Profile photo$')
        options=screen('photo-options')
        assert find(options,'Import from Microsoft') is None
        sh('mkdir','-p','/sdcard/Pictures')
        sh('cp','/sdcard/flow.png','/sdcard/Pictures/synthetic.png')
        sh('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file:///sdcard/Pictures/synthetic.png')
        time.sleep(2)
        tap(options,'Choose from gallery')
        picker=screen('picker',3)
        image=find(picker,':id/icon_thumbnail$|:id/photo_thumbnail$|^Photo taken|^Photo,|^Photo taken on')
        assert image is not None, 'Synthetic image missing from Android picker'
        sh('input','tap',*xy(image))
        selected=screen('selected',4)
        if find(selected,'^Add$|^Done$|^Select$') is not None and find(selected,'^Navigate up$') is None and find(selected,'^Profile photo$') is None:
            tap(selected,'^Add$|^Done$|^Select$')
            time.sleep(3)
        stop()
        launch()
        home=screen('home-photo')
        tap(home,'^Navigate up$')
        drawer=screen('photo-reloaded',3)
        assert find(home,':id/contact_picture$') is not None
        tap(drawer,'^Settings$')
        tap(screen('photo-settings',2),'^Profile photo$')
        settings=screen('photo-reset')
        tap(settings,'^Restore initials$')
        time.sleep(2)
        assert '.jpg' not in sh('ls','/data/data/'+pkg+'/files/account_avatars')
        record('GALLERY IMPORT AND RESET PASS')
        return
    if 'pdf' in sys.argv:
        tap(root,'Programma numero 00')
        message=screen('pdf-message',4)
        tap(message,':id/view_all_attachments$|^View$')
        document=screen('pdf-first',5)
        assert find(document,'Page 1 of 2') is not None, 'First PDF page unavailable'
        tap(document,'^Next page$')
        page2=screen('pdf-second',2)
        assert find(page2,'Page 2 of 2') is not None
        resize(2448,1848,'yes')
        opened=screen('pdf-fold',4)
        assert find(opened,'Page 2 of 2') is not None, 'Page lost on resize'
        tap(opened,'^Previous page$')
        first=screen('pdf-fold-first',2)
        assert find(first,'Page 1 of 2') is not None
        record('PDF PAGES AND RESIZE PASS')
        tap(first,'^Save a copy$')
        create=screen('pdf-save',4)
        assert find(create,'programma.pdf') is not None
        tap(create,'^Save$')
        preview=screen('pdf-back',4)
        assert find(preview,'Open with') is not None
        original=Path('/tmp/antlook-programma.pdf').read_bytes()
        copy=subprocess.check_output(['adb','exec-out','cat','/sdcard/Download/programma.pdf'],timeout=20)
        assert copy == original and copy.startswith(b'%PDF-'), 'PDF copy differs'
        record('PDF SAVE BYTE MATCH PASS')
        tap(preview,'^Open with')
        chooser=screen('pdf-open-with',3)
        assert find(chooser,'Page 1 of 2') is None
        packages={n.get('package','') for n in chooser.iter('node')}
        assert find(chooser,'programma.pdf') is not None or 'android' in packages
        record('PDF DOCUMENT PICKER AND CHOOSER PASS '+str(sorted(packages)))
        return
    if 'selection' in sys.argv:
        channel_lines=sh('dumpsys','notification','--noredact').splitlines()
        assert any('messages_channel_'+uid in line and 'NotificationChannel{' in line and 'mImportance=4' in line and 'mDeleted=true' not in line for line in channel_lines),'No high importance channel for this new mailbox'
        record('NEW MAIL HIGH IMPORTANCE PASS')
        for mode,w,h,night in [('closed',1248,1972,'no'),('open',2448,1848,'yes')]:
            resize(w,h,night)
            base=screen(mode+'-list',3)
            if find(base,'^Select$') is not None:
                tap(base,'^Select$')
            else:
                tap(base,'^More options$')
                menu=screen(mode+'-edit-menu')
                tap(menu,'^Select$')
            edit=screen(mode+'-selection')
            assert find(edit,'^Select all$') is not None and find(edit,'^Done$') is not None
            assert find(edit,'^Voice search$') is None
            one=xy(find(edit,'Programma numero 00'))[1]
            three=xy(find(edit,'Programma numero 02'))[1]
            sh('input','swipe',110,one,110,three,620)
            chosen=screen(mode+'-range',2)
            assert find(chosen,'^3 selected$') is not None,'Expected three checked rows'
            tap(chosen,'^More$')
            options=screen(mode+'-edit-menu')
            tap(options,'^Select all$')
            every=screen(mode+'-every')
            tap(every,'^More$')
            options=screen(mode+'-options')
            tap(options,'^Deselect all$')
            clear=screen(mode+'-clear')
            assert find(clear,'^Select all$') is not None
            tap(clear,'Programma numero 01')
            changed=screen(mode+'-one')
            assert find(changed,'^1 selected$') is not None
            if mode=='closed':tap(changed,'^Done$')
            else:sh('input','keyevent','BACK')
            restored=screen(mode+'-restored')
            assert find(restored,'^Voice search$') is not None and find(restored,'^Deselect all$') is None
            record('SELECTION RANGE, ALL, CLEAR, EXIT PASS '+mode)
        shortcuts=sh('dumpsys','shortcut')
        assert 'mail-compose' in shortcuts and 'mail-unread' in shortcuts
        stop()
        sh('am','start','-W','-a',pkg+'.COMPOSE','-n',pkg+'/com.fsck.k9.activity.MessageHomeActivity')
        draft=screen('shortcut-compose',4)
        check_compose_edges(draft)
        assert find(draft,':id/message_content$') is not None
        record('HOME SHORTCUT PASS')
        return
    if 'glass' in sys.argv:
        for mode,night in [('light','no'),('dark','yes')]:
            resize(1248,1972,night)
            base=screen(mode+'-base',3)
            tap(base,'^More options$')
            menu=screen(mode+'-overflow')
            tap(menu,'^Sort by')
            nested=screen(mode+'-sort')
            assert find(nested,'Date|Arrival|Sender') is not None
            sh('input','keyevent','BACK')
            time.sleep(1)
            tap(base,'^Filter messages,')
            filtered=screen(mode+'-filtered',2)
            tap(filtered,'^Filtered by$')
            filters=screen(mode+'-filters')
            header=find(filters,'^Filters$')
            assert header is not None
            x,y=xy(header)
            # Pause partway through dragging the title. Capture only this synthetic mailbox.
            proc=subprocess.Popen(['adb','shell','input','swipe',str(x),str(y),str(x),str(y+1280),'5400'])
            try:
                for step in (1,2):
                    time.sleep(1.7)
                    (d/(mode+'-pull-'+str(step)+'.png')).write_bytes(subprocess.check_output(['adb','exec-out','screencap','-p'],timeout=12))
            finally:
                assert proc.wait(timeout=12)==0
            closed=screen(mode+'-released',2)
            assert find(closed,'^Filters$') is None and find(closed,'^Turn off filters$') is not None
            tap(closed,'^Turn off filters$')
            time.sleep(2)
            record(mode+' MENU SUBMENU AND DRAG PASS')
        return
    if 'editing' in sys.argv:
        tap(root,'^Voice search$')
        permission=screen('mic-permission',2)
        if find(permission,':id/permission_deny_button$') is not None:
            tap(permission,':id/permission_deny_button$')
        fallback=screen('mic-declined',3)
        assert find(fallback,'^Search$') is not None and find(fallback,'^Google$') is None
        record('MIC PERMISSION FALLBACK PASS')
        stop()
        launch()
        root=screen('restart')
        tap(root,'^Compose$')
        root=screen('new-draft',3)
        root=focus_subject(root,'editing')
        sh('input','text','Prova')
        root=screen('editing-subject')
        tap(root,':id/message_content$')
        sh('input','text','ciao%s%sAda')
        root=screen('text-draft')
        check_compose_edges(root)
        tap(root,':id/mail_text_tool$')
        tools=screen('text-tools')
        def check_anchor(before, menu, button, last):
            top=int(re.findall(r'\d+',find(before,button).get('bounds'))[1])
            gap=top-xy(find(menu,last))[1]
            assert 0<gap<180, 'Menu is not directly above editor dock: '+str(gap)
            record('EDITOR ANCHOR PASS '+last+' gap='+str(gap))
        check_anchor(root,tools,':id/mail_text_tool$','Fix spacing')
        assert find(tools,'^Capitalize sentences$') is not None, 'Sentence case missing above IME'
        tap(tools,'^Writing tools$')
        check=screen('proofread',2)
        assert find(check,'^Ciao Ada$') is not None
        tap(check,'^Polish$')
        polish=screen('polish')
        tap(polish,'^Original text$')
        original=screen('original-text')
        assert any(node.get('text')=='ciao  Ada' for node in original.iter('node'))
        tap(original,'^Cancel$')
        unedited=screen('cancel-edit',2)
        assert any(node.get('text')=='ciao  Ada' for node in unedited.iter('node'))
        record('WRITING PREVIEW CANCEL PASS')
        tap(unedited,':id/message_content$')
        time.sleep(1)
        tap(screen('ime-again'),':id/mail_text_tool$')
        tools=screen('case-options')
        tap(tools,'^Capitalize sentences$')
        cased=screen('sentence-case',2)
        assert any(node.get('text')=='Ciao  Ada' for node in cased.iter('node'))
        record('SENTENCE CASE WITH IME PASS')
        tap(cased,':id/mail_text_tool$')
        tools=screen('text-spacing')
        tap(tools,'Fix spacing')
        fixed=screen('fixed-text',2)
        assert find(fixed,'^Ciao Ada$') is not None
        tap(fixed,':id/mail_text_tool$')
        tools=screen('text-list')
        tap(tools,'Bulleted list')
        body=screen('bullets')
        assert find(body,'• Ciao Ada') is not None
        record('TEXT TOOLS PASS')
        tap(body,':id/mail_undo_tool$')
        undone=screen('undo-text')
        assert find(undone,'^Ciao Ada$') is not None
        tap(undone,':id/mail_redo_tool$')
        body=screen('redo-text')
        assert find(body,'• Ciao Ada') is not None
        record('UNDO AND REDO PASS')
        tap(body,':id/mail_attach_tool$')
        attach=screen('attachments-menu')
        assert find(attach,'Attach file|Attach a file') is not None
        check_anchor(body,attach,':id/mail_attach_tool$','Attach file|Attach a file')
        sh('input','keyevent','BACK')
        time.sleep(1)
        area=screen('after-attach-menu')
        tap(area,':id/mail_photos_tool$')
        picker=screen('photo-library',4)
        assert any('photopicker' in n.get('package','').lower() or 'providers.media' in n.get('package','').lower() or 'documentsui' in n.get('package','').lower() for n in picker.iter('node'))
        sh('input','keyevent','BACK')
        body=screen('back-from-photos',3)
        assert find(body,'• Ciao Ada') is not None
        record('ATTACHMENT MENU AND PHOTO PICKER PASS')
        minimize(body)
        root=screen('minimized',6)
        tap(root,'^Prova$')
        saved=screen('saved-again',4)
        assert find(saved,'• Ciao Ada') is not None
        tap(saved,':id/message_content$')
        time.sleep(1)
        sh('input','keyevent','KEYCODE_MOVE_END')
        sh('input','text','.%svolevo%ssapere%sse%smartedi')
        rewrite=screen('rewrite-input',2)
        tap(rewrite,':id/mail_text_tool$')
        tap(screen('tools-again'),'^Writing tools$')
        corrected=screen('corrected',2)
        assert find(corrected,'Volevo sapere se martedì') is not None
        tap(corrected,'^Polish$')
        polite=screen('polite')
        assert find(polite,'Vorrei sapere se martedì') is not None
        tap(polite,'^Replace$')
        saved=screen('polished',2)
        assert find(saved,'Vorrei sapere se martedì') is not None
        record('PROOFREAD POLISH AND REPLACE PASS')
        tap(saved,':id/mail_more_tool$')
        more=screen('editor-menu')
        tap(more,'^Delete draft$')
        confirm=screen('confirm-delete',2)
        choices=[n for n in confirm.iter('node') if n.get('text')=='Delete draft' and n.get('clickable')=='true']
        if choices:sh('input','tap',*xy(choices[-1]))
        inbox=screen('after-delete',6)
        assert find(inbox,'Programma numero') is not None and find(inbox,'^Prova$') is None
        assert not Path('/tmp/fixture-envelope').exists()
        record('DRAFT DELETE PASS')
        return
    if 'files' in sys.argv:
        import email,email.policy,base64
        sh('am','start','-W','-n','it.antlook.attachmentfixture/.Share')
        share=screen('share-files',6)
        assert find(share,'Allegati') is not None
        tap(share,':id/to$')
        sh('input','text','file@example.test')
        sh('input','keyevent','KEYCODE_ENTER')
        ready=screen('share-addressed',2)
        tap(ready,':id/send$|^Send$')
        screen('share-sent',6)
        for _ in range(20):
            if Path('/tmp/fixture-envelope').exists():break
            time.sleep(1)
        msg=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
        assert 'FILE@EXAMPLE.TEST' in Path('/tmp/fixture-envelope').read_text()
        attached={p.get_filename():p.get_payload(decode=True) for p in msg.walk() if p.get_filename()}
        assert attached['allegato.txt']==b'Canale di prova',list(attached)
        assert attached['foto.png']==base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        assert any(b'https://example.test/agenda' in (p.get_payload(decode=True) or b'') for p in msg.walk())
        record('SMTP FILE IMAGE AND LINK PASS')
        return
    if 'gestures' in sys.argv:
        tap(root,'^Filter messages,')
        filtered=screen('filtered',2)
        assert find(filtered,'Programma numero 00') is not None
        assert find(filtered,'Programma numero 01') is None, 'Read message in unread filter'
        tap(filtered,'^Filtered by$')
        filters=screen('filter-panel')
        assert find(filters,'^Filters$') is not None
        sh('input','keyevent','BACK')
        time.sleep(1)
        tap(filtered,'^Turn off filters$')
        root=screen('reset',2)
        assert find(root,'Programma numero 01') is not None
        record('FILTER PASS')
        def subjects(tree):
            return [v.get('text') for v in tree.iter('node') if v.get('text','').startswith('Programma numero')]
        before=subjects(root)
        assert before[1].endswith("01")
        y=xy(find(root,'Programma numero 01'))[1]
        sh('input','swipe',125,y,485,y,490)
        screen('swipe-partial')
        sh('input','swipe',535,y,1045,y,440)
        changed=screen('marked-unread',2)
        assert subjects(changed)[:3]==before[:3], 'Unexpected change to arrival order'
        assert find(changed,'Unread · 14') is not None, 'Read state unchanged'
        record('PARTIAL SWIPE AND ARRIVAL ORDER PASS')
        root=changed
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',1070,y,517,y+4,430)
        screen('swipe-left')
        sh('input','swipe',400,1330,408,835,510)
        sh('input','swipe',400,700,400,1280,530)
        root=screen('after-scroll')
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',175,y,539,y,430)
        screen('swipe-right')
        sh('input','tap',334,y)
        shortcuts=screen('quick-reminder')
        assert find(shortcuts,'Scegli data e ora|Later|Tonight|Stasera') is not None, 'Right tray did not open reminder'
        sh('input','keyevent','BACK')
        time.sleep(1)
        record('QUICK REMINDER PASS')
        sh('input','swipe',380,1400,375,860,510)
        sh('input','swipe',380,680,385,1320,530)
        root=screen('swipe-reset')
        x,y=xy(find(root,'Programma numero'))
        sh('input','swipe',x,y,x,y,830)
        actions=screen('actions')
        assert find(actions,'Ricordamelo|Remind me') is not None, 'Missing message actions'
        if find(actions,'Ricordamelo|Remind me') is not None:
            tap(actions,'Ricordamelo|Remind me')
            when=screen('remind')
            if find(when,'più tardi|later|ora e data|data e ora') is not None:
                tap(when,'più tardi|later|ora e data|data e ora')
                cal=screen('calendar')
                assert find(cal,'Ricordamelo|Remind me') is not None, 'Missing date chooser'
                record('REMINDER CARD PASS')
        sh('input','keyevent','BACK')
        root=screen('list-return')
        if find(root,'Programma numero') is None or find(root,'Ricordamelo|Remind me') is not None:
            stop()
            launch()
            root=screen('list-reload')
        x,y=xy(find(root,'Programma numero 02'))
        sh('input','swipe',x,y,x,y,830)
        more=screen('brand-actions')
        tap(more,'^Forward$|^Inoltra$')
        forwarding=screen('forward',4)
        assert find(forwarding,'Programma numero 02') is not None and find(forwarding,':id/to$') is not None
        record('FORWARD EDITOR PASS')
        record('GESTURES PASS')
        return
    tap(root,'Programma numero')
    root=screen('closed-reader',7)
    assert find(root,':id/mail_language$') is not None, 'Missing English suggestion'
    def controls(tree):
        left=find(tree,':id/mail_digest$')
        right=find(tree,':id/mail_language$')
        assert left is not None and right is not None
        a,b=[list(map(int,re.findall(r'\d+',view.get('bounds')))) for view in (left,right)]
        assert a[1::2]==b[1::2] and a[2]<=b[0],(a,b)
    controls(root)
    record('READING BAR ALIGNMENT PASS')
    tap(root,'^More options$')
    options=screen('reading-tools')
    assert find(options,'Translate to Italian') is not None
    sh('input','keyevent','BACK')
    time.sleep(1)
    tap(root,':id/mail_digest$')
    digest=screen('digest',2)
    assert 'meeting' in find(digest,':id/mail_excerpt$').get('text','').lower()
    assert find(digest,':id/mail_overview_label$') is not None
    assert '×' not in find(digest,':id/mail_excerpt$').get('text','')
    controls(digest)
    record('INLINE SUMMARY PASS')
    tap(digest,':id/mail_digest$')
    time.sleep(1)
    tap(root,':id/mail_language$')
    translated=screen('translation',12)
    assert find(translated,':id/mail_excerpt$') is not None, 'Translation did not open'
    for i in range(12):
        result=find(translated,':id/mail_excerpt$').get('text','')
        if not re.search(r'Preparing|Translating',result):break
        translated=screen('translation-progress',5)
    assert 'Translation options' not in result
    record('INLINE TRANSLATION '+('MODEL UNAVAILABLE' if re.search('unavailable|Preparing|Translating',result) else 'OUTPUT '+result[:120]))
    tap(translated,':id/mail_language$')
    time.sleep(1)
    for n,w,h,mode in [('open',2448,1848,'yes'),('vertical',1848,2448,'no'),('closed',1248,1972,'yes')]:
        resize(w,h,mode)
        root=screen(n+'-reading',2)
        assert find(root,'Programma numero|Programma della giornata') is not None
        if n=='open':
            controls(root)
            def slots(tree):
                return [x.get('text') for x in tree.iter('node') if x.get('text','').startswith('Programma numero') and xy(x)[0]<920][:3]
            order=slots(root)
            assert order==['Programma numero 00','Programma numero 01','Programma numero 02'],order
            y=xy(find(root,'Programma numero 01'))[1]
            sh('input','swipe',115,y,375,y+105,390)
            screen('open-drift')
            sh('input','swipe',480,y,815,y+51,420)
            changed=screen('open-swiped',3)
            assert slots(changed)==order and find(changed,'unread, Anna Rossi') is not None
            assert find(changed,':id/mail_language$') is not None
            tap(changed,'Programma numero 02')
            nextmail=screen('open-selected',5)
            assert slots(nextmail)==order and find(nextmail,'unread, Netflix') is None
            record('OPEN PANE SWIPE DRIFT RESUME AND ORDER PASS')
    sh('input','keyevent','BACK')
    root=screen('back-inbox')
    if find(root,'Programma numero') is None:
        launch()
        root=screen('return-inbox')
    tap(root,'^Compose$|^Componi$|^Scrivi$|^Nuovo messaggio$')
    root=screen('compose',3)
    root=focus_subject(root,'compose')
    sh('input','text','Weekend')
    root=screen('subject')
    tap(root,':id/message_content$')
    sh('input','text','Promemoria')
    root=screen('body')
    tap(root,':id/mail_attach_tool$')
    menu=screen('signature-menu')
    tap(menu,'^Insert signature$')
    form=screen('signature-editor',2)
    entry=next(n for n in form.iter('node') if 'EditText' in n.get('class',''))
    sh('input','tap',*xy(entry))
    time.sleep(1)
    sh('input','keycombination','KEYCODE_CTRL_LEFT','KEYCODE_A')
    sh('input','text','FirmaAntlook21')
    form=screen('signature-filled')
    assert find(form,'FirmaAntlook21') is not None
    tap(form,'Save and insert')
    root=screen('signature-inserted',3)
    assert find(root,'FirmaAntlook21') is not None
    signature=find(root,':id/(upper|lower)_signature$')
    assert signature is not None
    def edges(node):return list(map(int,re.findall(r'\d+',node.get('bounds'))))
    marker=edges(signature)
    message=edges(find(root,':id/message_content$'))
    assert abs(marker[0]-message[0])<=1 and marker[1]>=message[3], 'Signature outside composer column'
    if find(root,':id/reply_to_expander$') is None or marker[3]>edges(find(root,':id/mail_attach_tool$'))[1]:
        assert 'mInputShown=true' in sh('dumpsys','input_method')
        sh('input','keyevent','BACK')
        root=screen('signature-no-keyboard',2)
        assert find(root,'FirmaAntlook21') is not None
    record('SIGNATURE INSERT PASS')
    sender=find(root,':id/reply_to_expander$')
    recipient=find(root,':id/recipient_expander$')
    assert sender is not None and recipient is not None
    assert abs(xy(sender)[0]-xy(recipient)[0])<=1, 'Mismatched disclosure arrows'
    record('ALIGNMENT PASS')
    resize(2448,1848,'yes')
    root=screen('opened-composer',2)
    check_compose_edges(root)
    assert find(root,'FirmaAntlook21') is not None, 'Signature not visible after opening Fold'
    record('SIGNATURE VISIBLE ON RESIZE PASS')
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    minimize(root)
    root=screen('draft',5)
    assert find(root,'Weekend') is not None
    tap(root,'^Compose$')
    second=screen('second-compose',2)
    second=focus_subject(second,'second')
    sh('input','text','Viaggio')
    time.sleep(1)
    minimize(second)
    stack=screen('stack',6)
    tap(stack,'^2 drafts$')
    choices=screen('choose-draft')
    assert find(choices,'Weekend') is not None and find(choices,'Viaggio') is not None
    record('DRAFT STACK PASS')
    tap(choices,'Weekend')
    root=screen('restored',4)
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    assert find(root,'FirmaAntlook21') is not None, 'Missing signature on draft recovery'
    record('DRAFT PASS')
    tap(root,':id/to$')
    addresses=['uno@example.test','due@example.test']
    for i,address in enumerate(addresses):
        sh('input','text',address)
        typed=screen('typed-'+str(i))
        assert address in find(typed,':id/to$').get('text',''), 'Input not delivered'
        sh('input','keyevent','KEYCODE_ENTER')
        root=screen('first-chip' if i==0 else 'recipients',2)
        displayed=find(root,':id/to$').get('text','').replace(' ','').rstrip(',')
        assert displayed==','.join(addresses[:i+1]), 'Unexpected recipients before sending: '+displayed
    x,y=xy(find(root,':id/send$|^Send$'))
    sh('input','swipe',x,y,x,y,850)
    actions=screen('send-options')
    when=find(actions,'Invia più tardi|Send later')
    assert when is not None
    discard=find(actions,'^Delete draft$')
    assert discard is not None and xy(when)[1]<xy(discard)[1]
    assert not Path('/tmp/fixture-envelope').exists()
    record('LONG PRESS OPTIONS NO SEND PASS')
    tap(actions,'Invia più tardi|Send later')
    later=screen('later')
    assert find(later,'Invia più tardi|Send later') is not None
    assert not Path('/tmp/fixture-envelope').exists()
    sh('input','keyevent','BACK')
    root=screen('later-canceled')
    record('LONG PRESS SEND LATER PASS')
    tap(root,':id/send$|^Send$')
    after=screen('sent',5)
    for i in range(12):
        if Path('/tmp/fixture-envelope').exists():break
        time.sleep(1)
    assert 'Weekend' in Path('/tmp/fixture-message').read_text(errors='replace')
    dest=Path('/tmp/fixture-envelope').read_text()
    assert 'UNO@EXAMPLE.TEST' in dest and 'DUE@EXAMPLE.TEST' in dest, dest
    record('SMTP TWO RECIPIENTS PASS')
    import email, email.policy
    sent=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
    message=sent.get_body(preferencelist=('plain','html')).get_content()
    assert message.count('FirmaAntlook21')==1, 'Expected exactly one signature in restored draft'
    record('SIGNATURE DRAFT AND SMTP PASS')
try:
    test()
finally:
    (d/'isolate-log.txt').write_text(sh('logcat','-d','-t','600','*:W'))
    crash=sh('logcat','-b','crash','-d')
    (d/'flow-crash.txt').write_text(crash)
    assert 'FATAL EXCEPTION' not in crash and 'Fatal signal' not in crash
).get('checked')=='false', 'Switch should turn off immediately'
        record('PHOTO SWITCH OFF PASS')
        sh('input','keyevent','BACK')
        time.sleep(2)
        stop()
        launch()
        compact=screen('compact-list',3)
        assert find(compact,'Programma numero 00') is not None
        assert find(compact,':id/contact_picture$') is None
        assert find(compact,':id/contact_picture_click_area$') is None
        record('COMPACT LIST AFTER RESTART PASS')
        tap(compact,'^Navigate up$')
        drawer=screen('compact-drawer')
        tap(drawer,'^Settings$')
        settings=screen('list-settings-again',2)
        tap(settings,'^Sender photos in list$')
        settings=screen('list-photos-on')
        tap(settings,'^Profile photo$')
        options=screen('photo-options')
        assert find(options,'Import from Microsoft') is None
        sh('mkdir','-p','/sdcard/Pictures')
        sh('cp','/sdcard/flow.png','/sdcard/Pictures/synthetic.png')
        sh('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file:///sdcard/Pictures/synthetic.png')
        time.sleep(2)
        tap(options,'Choose from gallery')
        picker=screen('picker',3)
        image=find(picker,':id/icon_thumbnail$|:id/photo_thumbnail$|^Photo taken|^Photo,|^Photo taken on')
        assert image is not None, 'Synthetic image missing from Android picker'
        sh('input','tap',*xy(image))
        selected=screen('selected',4)
        if find(selected,'^Add$|^Done$|^Select$') is not None and find(selected,'^Navigate up$') is None and find(selected,'^Profile photo$') is None:
            tap(selected,'^Add$|^Done$|^Select$')
            time.sleep(3)
        stop()
        launch()
        home=screen('home-photo')
        tap(home,'^Navigate up$')
        drawer=screen('photo-reloaded',3)
        assert find(home,':id/contact_picture$') is not None
        tap(drawer,'^Settings$')
        tap(screen('photo-settings',2),'^Profile photo$')
        settings=screen('photo-reset')
        tap(settings,'^Restore initials$')
        time.sleep(2)
        assert '.jpg' not in sh('ls','/data/data/'+pkg+'/files/account_avatars')
        record('GALLERY IMPORT AND RESET PASS')
        return
    if 'pdf' in sys.argv:
        tap(root,'Programma numero 00')
        message=screen('pdf-message',4)
        tap(message,':id/view_all_attachments$|^View$')
        document=screen('pdf-first',5)
        assert find(document,'Page 1 of 2') is not None, 'First PDF page unavailable'
        tap(document,'^Next page$')
        page2=screen('pdf-second',2)
        assert find(page2,'Page 2 of 2') is not None
        resize(2448,1848,'yes')
        opened=screen('pdf-fold',4)
        assert find(opened,'Page 2 of 2') is not None, 'Page lost on resize'
        tap(opened,'^Previous page$')
        first=screen('pdf-fold-first',2)
        assert find(first,'Page 1 of 2') is not None
        record('PDF PAGES AND RESIZE PASS')
        tap(first,'^Save a copy$')
        create=screen('pdf-save',4)
        assert find(create,'programma.pdf') is not None
        tap(create,'^Save$')
        preview=screen('pdf-back',4)
        assert find(preview,'Open with') is not None
        original=Path('/tmp/antlook-programma.pdf').read_bytes()
        copy=subprocess.check_output(['adb','exec-out','cat','/sdcard/Download/programma.pdf'],timeout=20)
        assert copy == original and copy.startswith(b'%PDF-'), 'PDF copy differs'
        record('PDF SAVE BYTE MATCH PASS')
        tap(preview,'^Open with')
        chooser=screen('pdf-open-with',3)
        assert find(chooser,'Page 1 of 2') is None
        packages={n.get('package','') for n in chooser.iter('node')}
        assert find(chooser,'programma.pdf') is not None or 'android' in packages
        record('PDF DOCUMENT PICKER AND CHOOSER PASS '+str(sorted(packages)))
        return
    if 'selection' in sys.argv:
        channel_lines=sh('dumpsys','notification','--noredact').splitlines()
        assert any('messages_channel_'+uid in line and 'NotificationChannel{' in line and 'mImportance=4' in line and 'mDeleted=true' not in line for line in channel_lines),'No high importance channel for this new mailbox'
        record('NEW MAIL HIGH IMPORTANCE PASS')
        for mode,w,h,night in [('closed',1248,1972,'no'),('open',2448,1848,'yes')]:
            resize(w,h,night)
            base=screen(mode+'-list',3)
            if find(base,'^Select$') is not None:
                tap(base,'^Select$')
            else:
                tap(base,'^More options$')
                menu=screen(mode+'-edit-menu')
                tap(menu,'^Select$')
            edit=screen(mode+'-selection')
            assert find(edit,'^Select all$') is not None and find(edit,'^Done$') is not None
            assert find(edit,'^Voice search$') is None
            one=xy(find(edit,'Programma numero 00'))[1]
            three=xy(find(edit,'Programma numero 02'))[1]
            sh('input','swipe',110,one,110,three,620)
            chosen=screen(mode+'-range',2)
            assert find(chosen,'^3 selected$') is not None,'Expected three checked rows'
            tap(chosen,'^More$')
            options=screen(mode+'-edit-menu')
            tap(options,'^Select all$')
            every=screen(mode+'-every')
            tap(every,'^More$')
            options=screen(mode+'-options')
            tap(options,'^Deselect all$')
            clear=screen(mode+'-clear')
            assert find(clear,'^Select all$') is not None
            tap(clear,'Programma numero 01')
            changed=screen(mode+'-one')
            assert find(changed,'^1 selected$') is not None
            if mode=='closed':tap(changed,'^Done$')
            else:sh('input','keyevent','BACK')
            restored=screen(mode+'-restored')
            assert find(restored,'^Voice search$') is not None and find(restored,'^Deselect all$') is None
            record('SELECTION RANGE, ALL, CLEAR, EXIT PASS '+mode)
        shortcuts=sh('dumpsys','shortcut')
        assert 'mail-compose' in shortcuts and 'mail-unread' in shortcuts
        stop()
        sh('am','start','-W','-a',pkg+'.COMPOSE','-n',pkg+'/com.fsck.k9.activity.MessageHomeActivity')
        draft=screen('shortcut-compose',4)
        check_compose_edges(draft)
        assert find(draft,':id/message_content$') is not None
        record('HOME SHORTCUT PASS')
        return
    if 'glass' in sys.argv:
        for mode,night in [('light','no'),('dark','yes')]:
            resize(1248,1972,night)
            base=screen(mode+'-base',3)
            tap(base,'^More options$')
            menu=screen(mode+'-overflow')
            tap(menu,'^Sort by')
            nested=screen(mode+'-sort')
            assert find(nested,'Date|Arrival|Sender') is not None
            sh('input','keyevent','BACK')
            time.sleep(1)
            tap(base,'^Filter messages,')
            filtered=screen(mode+'-filtered',2)
            tap(filtered,'^Filtered by$')
            filters=screen(mode+'-filters')
            header=find(filters,'^Filters$')
            assert header is not None
            x,y=xy(header)
            # Pause partway through dragging the title. Capture only this synthetic mailbox.
            proc=subprocess.Popen(['adb','shell','input','swipe',str(x),str(y),str(x),str(y+1280),'5400'])
            try:
                for step in (1,2):
                    time.sleep(1.7)
                    (d/(mode+'-pull-'+str(step)+'.png')).write_bytes(subprocess.check_output(['adb','exec-out','screencap','-p'],timeout=12))
            finally:
                assert proc.wait(timeout=12)==0
            closed=screen(mode+'-released',2)
            assert find(closed,'^Filters$') is None and find(closed,'^Turn off filters$') is not None
            tap(closed,'^Turn off filters$')
            time.sleep(2)
            record(mode+' MENU SUBMENU AND DRAG PASS')
        return
    if 'editing' in sys.argv:
        tap(root,'^Voice search$')
        permission=screen('mic-permission',2)
        if find(permission,':id/permission_deny_button$') is not None:
            tap(permission,':id/permission_deny_button$')
        fallback=screen('mic-declined',3)
        assert find(fallback,'^Search$') is not None and find(fallback,'^Google$') is None
        record('MIC PERMISSION FALLBACK PASS')
        stop()
        launch()
        root=screen('restart')
        tap(root,'^Compose$')
        root=screen('new-draft',3)
        root=focus_subject(root,'editing')
        sh('input','text','Prova')
        root=screen('editing-subject')
        tap(root,':id/message_content$')
        sh('input','text','ciao%s%sAda')
        root=screen('text-draft')
        check_compose_edges(root)
        tap(root,':id/mail_text_tool$')
        tools=screen('text-tools')
        def check_anchor(before, menu, button, last):
            top=int(re.findall(r'\d+',find(before,button).get('bounds'))[1])
            gap=top-xy(find(menu,last))[1]
            assert 0<gap<180, 'Menu is not directly above editor dock: '+str(gap)
            record('EDITOR ANCHOR PASS '+last+' gap='+str(gap))
        check_anchor(root,tools,':id/mail_text_tool$','Fix spacing')
        assert find(tools,'^Capitalize sentences$') is not None, 'Sentence case missing above IME'
        tap(tools,'^Writing tools$')
        check=screen('proofread',2)
        assert find(check,'^Ciao Ada$') is not None
        tap(check,'^Polish$')
        polish=screen('polish')
        tap(polish,'^Original text$')
        original=screen('original-text')
        assert any(node.get('text')=='ciao  Ada' for node in original.iter('node'))
        tap(original,'^Cancel$')
        unedited=screen('cancel-edit',2)
        assert any(node.get('text')=='ciao  Ada' for node in unedited.iter('node'))
        record('WRITING PREVIEW CANCEL PASS')
        tap(unedited,':id/message_content$')
        time.sleep(1)
        tap(screen('ime-again'),':id/mail_text_tool$')
        tools=screen('case-options')
        tap(tools,'^Capitalize sentences$')
        cased=screen('sentence-case',2)
        assert any(node.get('text')=='Ciao  Ada' for node in cased.iter('node'))
        record('SENTENCE CASE WITH IME PASS')
        tap(cased,':id/mail_text_tool$')
        tools=screen('text-spacing')
        tap(tools,'Fix spacing')
        fixed=screen('fixed-text',2)
        assert find(fixed,'^Ciao Ada$') is not None
        tap(fixed,':id/mail_text_tool$')
        tools=screen('text-list')
        tap(tools,'Bulleted list')
        body=screen('bullets')
        assert find(body,'• Ciao Ada') is not None
        record('TEXT TOOLS PASS')
        tap(body,':id/mail_undo_tool$')
        undone=screen('undo-text')
        assert find(undone,'^Ciao Ada$') is not None
        tap(undone,':id/mail_redo_tool$')
        body=screen('redo-text')
        assert find(body,'• Ciao Ada') is not None
        record('UNDO AND REDO PASS')
        tap(body,':id/mail_attach_tool$')
        attach=screen('attachments-menu')
        assert find(attach,'Attach file|Attach a file') is not None
        check_anchor(body,attach,':id/mail_attach_tool$','Attach file|Attach a file')
        sh('input','keyevent','BACK')
        time.sleep(1)
        area=screen('after-attach-menu')
        tap(area,':id/mail_photos_tool$')
        picker=screen('photo-library',4)
        assert any('photopicker' in n.get('package','').lower() or 'providers.media' in n.get('package','').lower() or 'documentsui' in n.get('package','').lower() for n in picker.iter('node'))
        sh('input','keyevent','BACK')
        body=screen('back-from-photos',3)
        assert find(body,'• Ciao Ada') is not None
        record('ATTACHMENT MENU AND PHOTO PICKER PASS')
        minimize(body)
        root=screen('minimized',6)
        tap(root,'^Prova$')
        saved=screen('saved-again',4)
        assert find(saved,'• Ciao Ada') is not None
        tap(saved,':id/message_content$')
        time.sleep(1)
        sh('input','keyevent','KEYCODE_MOVE_END')
        sh('input','text','.%svolevo%ssapere%sse%smartedi')
        rewrite=screen('rewrite-input',2)
        tap(rewrite,':id/mail_text_tool$')
        tap(screen('tools-again'),'^Writing tools$')
        corrected=screen('corrected',2)
        assert find(corrected,'Volevo sapere se martedì') is not None
        tap(corrected,'^Polish$')
        polite=screen('polite')
        assert find(polite,'Vorrei sapere se martedì') is not None
        tap(polite,'^Replace$')
        saved=screen('polished',2)
        assert find(saved,'Vorrei sapere se martedì') is not None
        record('PROOFREAD POLISH AND REPLACE PASS')
        tap(saved,':id/mail_more_tool$')
        more=screen('editor-menu')
        tap(more,'^Delete draft$')
        confirm=screen('confirm-delete',2)
        choices=[n for n in confirm.iter('node') if n.get('text')=='Delete draft' and n.get('clickable')=='true']
        if choices:sh('input','tap',*xy(choices[-1]))
        inbox=screen('after-delete',6)
        assert find(inbox,'Programma numero') is not None and find(inbox,'^Prova$') is None
        assert not Path('/tmp/fixture-envelope').exists()
        record('DRAFT DELETE PASS')
        return
    if 'files' in sys.argv:
        import email,email.policy,base64
        sh('am','start','-W','-n','it.antlook.attachmentfixture/.Share')
        share=screen('share-files',6)
        assert find(share,'Allegati') is not None
        tap(share,':id/to$')
        sh('input','text','file@example.test')
        sh('input','keyevent','KEYCODE_ENTER')
        ready=screen('share-addressed',2)
        tap(ready,':id/send$|^Send$')
        screen('share-sent',6)
        for _ in range(20):
            if Path('/tmp/fixture-envelope').exists():break
            time.sleep(1)
        msg=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
        assert 'FILE@EXAMPLE.TEST' in Path('/tmp/fixture-envelope').read_text()
        attached={p.get_filename():p.get_payload(decode=True) for p in msg.walk() if p.get_filename()}
        assert attached['allegato.txt']==b'Canale di prova',list(attached)
        assert attached['foto.png']==base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        assert any(b'https://example.test/agenda' in (p.get_payload(decode=True) or b'') for p in msg.walk())
        record('SMTP FILE IMAGE AND LINK PASS')
        return
    if 'gestures' in sys.argv:
        tap(root,'^Filter messages,')
        filtered=screen('filtered',2)
        assert find(filtered,'Programma numero 00') is not None
        assert find(filtered,'Programma numero 01') is None, 'Read message in unread filter'
        tap(filtered,'^Filtered by$')
        filters=screen('filter-panel')
        assert find(filters,'^Filters$') is not None
        sh('input','keyevent','BACK')
        time.sleep(1)
        tap(filtered,'^Turn off filters$')
        root=screen('reset',2)
        assert find(root,'Programma numero 01') is not None
        record('FILTER PASS')
        def subjects(tree):
            return [v.get('text') for v in tree.iter('node') if v.get('text','').startswith('Programma numero')]
        before=subjects(root)
        assert before[1].endswith("01")
        y=xy(find(root,'Programma numero 01'))[1]
        sh('input','swipe',125,y,485,y,490)
        screen('swipe-partial')
        sh('input','swipe',535,y,1045,y,440)
        changed=screen('marked-unread',2)
        assert subjects(changed)[:3]==before[:3], 'Unexpected change to arrival order'
        assert find(changed,'Unread · 14') is not None, 'Read state unchanged'
        record('PARTIAL SWIPE AND ARRIVAL ORDER PASS')
        root=changed
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',1070,y,517,y+4,430)
        screen('swipe-left')
        sh('input','swipe',400,1330,408,835,510)
        sh('input','swipe',400,700,400,1280,530)
        root=screen('after-scroll')
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',175,y,539,y,430)
        screen('swipe-right')
        sh('input','tap',334,y)
        shortcuts=screen('quick-reminder')
        assert find(shortcuts,'Scegli data e ora|Later|Tonight|Stasera') is not None, 'Right tray did not open reminder'
        sh('input','keyevent','BACK')
        time.sleep(1)
        record('QUICK REMINDER PASS')
        sh('input','swipe',380,1400,375,860,510)
        sh('input','swipe',380,680,385,1320,530)
        root=screen('swipe-reset')
        x,y=xy(find(root,'Programma numero'))
        sh('input','swipe',x,y,x,y,830)
        actions=screen('actions')
        assert find(actions,'Ricordamelo|Remind me') is not None, 'Missing message actions'
        if find(actions,'Ricordamelo|Remind me') is not None:
            tap(actions,'Ricordamelo|Remind me')
            when=screen('remind')
            if find(when,'più tardi|later|ora e data|data e ora') is not None:
                tap(when,'più tardi|later|ora e data|data e ora')
                cal=screen('calendar')
                assert find(cal,'Ricordamelo|Remind me') is not None, 'Missing date chooser'
                record('REMINDER CARD PASS')
        sh('input','keyevent','BACK')
        root=screen('list-return')
        if find(root,'Programma numero') is None or find(root,'Ricordamelo|Remind me') is not None:
            stop()
            launch()
            root=screen('list-reload')
        x,y=xy(find(root,'Programma numero 02'))
        sh('input','swipe',x,y,x,y,830)
        more=screen('brand-actions')
        tap(more,'^Forward$|^Inoltra$')
        forwarding=screen('forward',4)
        assert find(forwarding,'Programma numero 02') is not None and find(forwarding,':id/to$') is not None
        record('FORWARD EDITOR PASS')
        record('GESTURES PASS')
        return
    tap(root,'Programma numero')
    root=screen('closed-reader',7)
    assert find(root,':id/mail_language$') is not None, 'Missing English suggestion'
    def controls(tree):
        left=find(tree,':id/mail_digest$')
        right=find(tree,':id/mail_language$')
        assert left is not None and right is not None
        a,b=[list(map(int,re.findall(r'\d+',view.get('bounds')))) for view in (left,right)]
        assert a[1::2]==b[1::2] and a[2]<=b[0],(a,b)
    controls(root)
    record('READING BAR ALIGNMENT PASS')
    tap(root,'^More options$')
    options=screen('reading-tools')
    assert find(options,'Translate to Italian') is not None
    sh('input','keyevent','BACK')
    time.sleep(1)
    tap(root,':id/mail_digest$')
    digest=screen('digest',2)
    assert 'meeting' in find(digest,':id/mail_excerpt$').get('text','').lower()
    assert find(digest,':id/mail_overview_label$') is not None
    assert '×' not in find(digest,':id/mail_excerpt$').get('text','')
    controls(digest)
    record('INLINE SUMMARY PASS')
    tap(digest,':id/mail_digest$')
    time.sleep(1)
    tap(root,':id/mail_language$')
    translated=screen('translation',12)
    assert find(translated,':id/mail_excerpt$') is not None, 'Translation did not open'
    for i in range(12):
        result=find(translated,':id/mail_excerpt$').get('text','')
        if not re.search(r'Preparing|Translating',result):break
        translated=screen('translation-progress',5)
    assert 'Translation options' not in result
    record('INLINE TRANSLATION '+('MODEL UNAVAILABLE' if re.search('unavailable|Preparing|Translating',result) else 'OUTPUT '+result[:120]))
    tap(translated,':id/mail_language$')
    time.sleep(1)
    for n,w,h,mode in [('open',2448,1848,'yes'),('vertical',1848,2448,'no'),('closed',1248,1972,'yes')]:
        resize(w,h,mode)
        root=screen(n+'-reading',2)
        assert find(root,'Programma numero|Programma della giornata') is not None
        if n=='open':
            controls(root)
            def slots(tree):
                return [x.get('text') for x in tree.iter('node') if x.get('text','').startswith('Programma numero') and xy(x)[0]<920][:3]
            order=slots(root)
            assert order==['Programma numero 00','Programma numero 01','Programma numero 02'],order
            y=xy(find(root,'Programma numero 01'))[1]
            sh('input','swipe',115,y,375,y+105,390)
            screen('open-drift')
            sh('input','swipe',480,y,815,y+51,420)
            changed=screen('open-swiped',3)
            assert slots(changed)==order and find(changed,'unread, Anna Rossi') is not None
            assert find(changed,':id/mail_language$') is not None
            tap(changed,'Programma numero 02')
            nextmail=screen('open-selected',5)
            assert slots(nextmail)==order and find(nextmail,'unread, Netflix') is None
            record('OPEN PANE SWIPE DRIFT RESUME AND ORDER PASS')
    sh('input','keyevent','BACK')
    root=screen('back-inbox')
    if find(root,'Programma numero') is None:
        launch()
        root=screen('return-inbox')
    tap(root,'^Compose$|^Componi$|^Scrivi$|^Nuovo messaggio$')
    root=screen('compose',3)
    root=focus_subject(root,'compose')
    sh('input','text','Weekend')
    root=screen('subject')
    tap(root,':id/message_content$')
    sh('input','text','Promemoria')
    root=screen('body')
    tap(root,':id/mail_attach_tool$')
    menu=screen('signature-menu')
    tap(menu,'^Insert signature$')
    form=screen('signature-editor',2)
    entry=next(n for n in form.iter('node') if 'EditText' in n.get('class',''))
    sh('input','tap',*xy(entry))
    time.sleep(1)
    sh('input','keycombination','KEYCODE_CTRL_LEFT','KEYCODE_A')
    sh('input','text','FirmaAntlook21')
    form=screen('signature-filled')
    assert find(form,'FirmaAntlook21') is not None
    tap(form,'Save and insert')
    root=screen('signature-inserted',3)
    assert find(root,'FirmaAntlook21') is not None
    signature=find(root,':id/(upper|lower)_signature$')
    assert signature is not None
    def edges(node):return list(map(int,re.findall(r'\d+',node.get('bounds'))))
    marker=edges(signature)
    message=edges(find(root,':id/message_content$'))
    assert abs(marker[0]-message[0])<=1 and marker[1]>=message[3], 'Signature outside composer column'
    if find(root,':id/reply_to_expander$') is None or marker[3]>edges(find(root,':id/mail_attach_tool$'))[1]:
        assert 'mInputShown=true' in sh('dumpsys','input_method')
        sh('input','keyevent','BACK')
        root=screen('signature-no-keyboard',2)
        assert find(root,'FirmaAntlook21') is not None
    record('SIGNATURE INSERT PASS')
    sender=find(root,':id/reply_to_expander$')
    recipient=find(root,':id/recipient_expander$')
    assert sender is not None and recipient is not None
    assert abs(xy(sender)[0]-xy(recipient)[0])<=1, 'Mismatched disclosure arrows'
    record('ALIGNMENT PASS')
    resize(2448,1848,'yes')
    root=screen('opened-composer',2)
    check_compose_edges(root)
    assert find(root,'FirmaAntlook21') is not None, 'Signature not visible after opening Fold'
    record('SIGNATURE VISIBLE ON RESIZE PASS')
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    minimize(root)
    root=screen('draft',5)
    assert find(root,'Weekend') is not None
    tap(root,'^Compose$')
    second=screen('second-compose',2)
    second=focus_subject(second,'second')
    sh('input','text','Viaggio')
    time.sleep(1)
    minimize(second)
    stack=screen('stack',6)
    tap(stack,'^2 drafts$')
    choices=screen('choose-draft')
    assert find(choices,'Weekend') is not None and find(choices,'Viaggio') is not None
    record('DRAFT STACK PASS')
    tap(choices,'Weekend')
    root=screen('restored',4)
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    assert find(root,'FirmaAntlook21') is not None, 'Missing signature on draft recovery'
    record('DRAFT PASS')
    tap(root,':id/to$')
    addresses=['uno@example.test','due@example.test']
    for i,address in enumerate(addresses):
        sh('input','text',address)
        typed=screen('typed-'+str(i))
        assert address in find(typed,':id/to$').get('text',''), 'Input not delivered'
        sh('input','keyevent','KEYCODE_ENTER')
        root=screen('first-chip' if i==0 else 'recipients',2)
        displayed=find(root,':id/to$').get('text','').replace(' ','').rstrip(',')
        assert displayed==','.join(addresses[:i+1]), 'Unexpected recipients before sending: '+displayed
    x,y=xy(find(root,':id/send$|^Send$'))
    sh('input','swipe',x,y,x,y,850)
    actions=screen('send-options')
    when=find(actions,'Invia più tardi|Send later')
    assert when is not None
    discard=find(actions,'^Delete draft$')
    assert discard is not None and xy(when)[1]<xy(discard)[1]
    assert not Path('/tmp/fixture-envelope').exists()
    record('LONG PRESS OPTIONS NO SEND PASS')
    tap(actions,'Invia più tardi|Send later')
    later=screen('later')
    assert find(later,'Invia più tardi|Send later') is not None
    assert not Path('/tmp/fixture-envelope').exists()
    sh('input','keyevent','BACK')
    root=screen('later-canceled')
    record('LONG PRESS SEND LATER PASS')
    tap(root,':id/send$|^Send$')
    after=screen('sent',5)
    for i in range(12):
        if Path('/tmp/fixture-envelope').exists():break
        time.sleep(1)
    assert 'Weekend' in Path('/tmp/fixture-message').read_text(errors='replace')
    dest=Path('/tmp/fixture-envelope').read_text()
    assert 'UNO@EXAMPLE.TEST' in dest and 'DUE@EXAMPLE.TEST' in dest, dest
    record('SMTP TWO RECIPIENTS PASS')
    import email, email.policy
    sent=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
    message=sent.get_body(preferencelist=('plain','html')).get_content()
    assert message.count('FirmaAntlook21')==1, 'Expected exactly one signature in restored draft'
    record('SIGNATURE DRAFT AND SMTP PASS')
try:
    test()
finally:
    (d/'isolate-log.txt').write_text(sh('logcat','-d','-t','600','*:W'))
    crash=sh('logcat','-b','crash','-d')
    (d/'flow-crash.txt').write_text(crash)
    assert 'FATAL EXCEPTION' not in crash and 'Fatal signal' not in crash
).get('checked')=='true', 'Switch should turn on immediately'
        record('PHOTO SWITCH ON PASS')
        tap(settings,'^Profile photo$')
        options=screen('photo-options')
        assert find(options,'Import from Microsoft') is None
        sh('mkdir','-p','/sdcard/Pictures')
        sh('cp','/sdcard/flow.png','/sdcard/Pictures/synthetic.png')
        sh('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file:///sdcard/Pictures/synthetic.png')
        time.sleep(2)
        tap(options,'Choose from gallery')
        picker=screen('picker',3)
        image=find(picker,':id/icon_thumbnail$|:id/photo_thumbnail$|^Photo taken|^Photo,|^Photo taken on')
        assert image is not None, 'Synthetic image missing from Android picker'
        sh('input','tap',*xy(image))
        selected=screen('selected',4)
        if find(selected,'^Add$|^Done$|^Select$') is not None and find(selected,'^Navigate up$') is None and find(selected,'^Profile photo$') is None:
            tap(selected,'^Add$|^Done$|^Select$')
            time.sleep(3)
        stop()
        launch()
        home=screen('home-photo')
        tap(home,'^Navigate up$')
        drawer=screen('photo-reloaded',3)
        assert find(home,':id/contact_picture$') is not None
        tap(drawer,'^Settings$')
        tap(screen('photo-settings',2),'^Profile photo$')
        settings=screen('photo-reset')
        tap(settings,'^Restore initials$')
        time.sleep(2)
        assert '.jpg' not in sh('ls','/data/data/'+pkg+'/files/account_avatars')
        record('GALLERY IMPORT AND RESET PASS')
        return
    if 'pdf' in sys.argv:
        tap(root,'Programma numero 00')
        message=screen('pdf-message',4)
        tap(message,':id/view_all_attachments$|^View$')
        document=screen('pdf-first',5)
        assert find(document,'Page 1 of 2') is not None, 'First PDF page unavailable'
        tap(document,'^Next page$')
        page2=screen('pdf-second',2)
        assert find(page2,'Page 2 of 2') is not None
        resize(2448,1848,'yes')
        opened=screen('pdf-fold',4)
        assert find(opened,'Page 2 of 2') is not None, 'Page lost on resize'
        tap(opened,'^Previous page$')
        first=screen('pdf-fold-first',2)
        assert find(first,'Page 1 of 2') is not None
        record('PDF PAGES AND RESIZE PASS')
        tap(first,'^Save a copy$')
        create=screen('pdf-save',4)
        assert find(create,'programma.pdf') is not None
        tap(create,'^Save$')
        preview=screen('pdf-back',4)
        assert find(preview,'Open with') is not None
        original=Path('/tmp/antlook-programma.pdf').read_bytes()
        copy=subprocess.check_output(['adb','exec-out','cat','/sdcard/Download/programma.pdf'],timeout=20)
        assert copy == original and copy.startswith(b'%PDF-'), 'PDF copy differs'
        record('PDF SAVE BYTE MATCH PASS')
        tap(preview,'^Open with')
        chooser=screen('pdf-open-with',3)
        assert find(chooser,'Page 1 of 2') is None
        packages={n.get('package','') for n in chooser.iter('node')}
        assert find(chooser,'programma.pdf') is not None or 'android' in packages
        record('PDF DOCUMENT PICKER AND CHOOSER PASS '+str(sorted(packages)))
        return
    if 'selection' in sys.argv:
        channel_lines=sh('dumpsys','notification','--noredact').splitlines()
        assert any('messages_channel_'+uid in line and 'NotificationChannel{' in line and 'mImportance=4' in line and 'mDeleted=true' not in line for line in channel_lines),'No high importance channel for this new mailbox'
        record('NEW MAIL HIGH IMPORTANCE PASS')
        for mode,w,h,night in [('closed',1248,1972,'no'),('open',2448,1848,'yes')]:
            resize(w,h,night)
            base=screen(mode+'-list',3)
            if find(base,'^Select$') is not None:
                tap(base,'^Select$')
            else:
                tap(base,'^More options$')
                menu=screen(mode+'-edit-menu')
                tap(menu,'^Select$')
            edit=screen(mode+'-selection')
            assert find(edit,'^Select all$') is not None and find(edit,'^Done$') is not None
            assert find(edit,'^Voice search$') is None
            one=xy(find(edit,'Programma numero 00'))[1]
            three=xy(find(edit,'Programma numero 02'))[1]
            sh('input','swipe',110,one,110,three,620)
            chosen=screen(mode+'-range',2)
            assert find(chosen,'^3 selected$') is not None,'Expected three checked rows'
            tap(chosen,'^More$')
            options=screen(mode+'-edit-menu')
            tap(options,'^Select all$')
            every=screen(mode+'-every')
            tap(every,'^More$')
            options=screen(mode+'-options')
            tap(options,'^Deselect all$')
            clear=screen(mode+'-clear')
            assert find(clear,'^Select all$') is not None
            tap(clear,'Programma numero 01')
            changed=screen(mode+'-one')
            assert find(changed,'^1 selected$') is not None
            if mode=='closed':tap(changed,'^Done$')
            else:sh('input','keyevent','BACK')
            restored=screen(mode+'-restored')
            assert find(restored,'^Voice search$') is not None and find(restored,'^Deselect all$') is None
            record('SELECTION RANGE, ALL, CLEAR, EXIT PASS '+mode)
        shortcuts=sh('dumpsys','shortcut')
        assert 'mail-compose' in shortcuts and 'mail-unread' in shortcuts
        stop()
        sh('am','start','-W','-a',pkg+'.COMPOSE','-n',pkg+'/com.fsck.k9.activity.MessageHomeActivity')
        draft=screen('shortcut-compose',4)
        check_compose_edges(draft)
        assert find(draft,':id/message_content$') is not None
        record('HOME SHORTCUT PASS')
        return
    if 'glass' in sys.argv:
        for mode,night in [('light','no'),('dark','yes')]:
            resize(1248,1972,night)
            base=screen(mode+'-base',3)
            tap(base,'^More options$')
            menu=screen(mode+'-overflow')
            tap(menu,'^Sort by')
            nested=screen(mode+'-sort')
            assert find(nested,'Date|Arrival|Sender') is not None
            sh('input','keyevent','BACK')
            time.sleep(1)
            tap(base,'^Filter messages,')
            filtered=screen(mode+'-filtered',2)
            tap(filtered,'^Filtered by$')
            filters=screen(mode+'-filters')
            header=find(filters,'^Filters$')
            assert header is not None
            x,y=xy(header)
            # Pause partway through dragging the title. Capture only this synthetic mailbox.
            proc=subprocess.Popen(['adb','shell','input','swipe',str(x),str(y),str(x),str(y+1280),'5400'])
            try:
                for step in (1,2):
                    time.sleep(1.7)
                    (d/(mode+'-pull-'+str(step)+'.png')).write_bytes(subprocess.check_output(['adb','exec-out','screencap','-p'],timeout=12))
            finally:
                assert proc.wait(timeout=12)==0
            closed=screen(mode+'-released',2)
            assert find(closed,'^Filters$') is None and find(closed,'^Turn off filters$') is not None
            tap(closed,'^Turn off filters$')
            time.sleep(2)
            record(mode+' MENU SUBMENU AND DRAG PASS')
        return
    if 'editing' in sys.argv:
        tap(root,'^Voice search$')
        permission=screen('mic-permission',2)
        if find(permission,':id/permission_deny_button$') is not None:
            tap(permission,':id/permission_deny_button$')
        fallback=screen('mic-declined',3)
        assert find(fallback,'^Search$') is not None and find(fallback,'^Google$') is None
        record('MIC PERMISSION FALLBACK PASS')
        stop()
        launch()
        root=screen('restart')
        tap(root,'^Compose$')
        root=screen('new-draft',3)
        root=focus_subject(root,'editing')
        sh('input','text','Prova')
        root=screen('editing-subject')
        tap(root,':id/message_content$')
        sh('input','text','ciao%s%sAda')
        root=screen('text-draft')
        check_compose_edges(root)
        tap(root,':id/mail_text_tool$')
        tools=screen('text-tools')
        def check_anchor(before, menu, button, last):
            top=int(re.findall(r'\d+',find(before,button).get('bounds'))[1])
            gap=top-xy(find(menu,last))[1]
            assert 0<gap<180, 'Menu is not directly above editor dock: '+str(gap)
            record('EDITOR ANCHOR PASS '+last+' gap='+str(gap))
        check_anchor(root,tools,':id/mail_text_tool$','Fix spacing')
        assert find(tools,'^Capitalize sentences$') is not None, 'Sentence case missing above IME'
        tap(tools,'^Writing tools$')
        check=screen('proofread',2)
        assert find(check,'^Ciao Ada$') is not None
        tap(check,'^Polish$')
        polish=screen('polish')
        tap(polish,'^Original text$')
        original=screen('original-text')
        assert any(node.get('text')=='ciao  Ada' for node in original.iter('node'))
        tap(original,'^Cancel$')
        unedited=screen('cancel-edit',2)
        assert any(node.get('text')=='ciao  Ada' for node in unedited.iter('node'))
        record('WRITING PREVIEW CANCEL PASS')
        tap(unedited,':id/message_content$')
        time.sleep(1)
        tap(screen('ime-again'),':id/mail_text_tool$')
        tools=screen('case-options')
        tap(tools,'^Capitalize sentences$')
        cased=screen('sentence-case',2)
        assert any(node.get('text')=='Ciao  Ada' for node in cased.iter('node'))
        record('SENTENCE CASE WITH IME PASS')
        tap(cased,':id/mail_text_tool$')
        tools=screen('text-spacing')
        tap(tools,'Fix spacing')
        fixed=screen('fixed-text',2)
        assert find(fixed,'^Ciao Ada$') is not None
        tap(fixed,':id/mail_text_tool$')
        tools=screen('text-list')
        tap(tools,'Bulleted list')
        body=screen('bullets')
        assert find(body,'• Ciao Ada') is not None
        record('TEXT TOOLS PASS')
        tap(body,':id/mail_undo_tool$')
        undone=screen('undo-text')
        assert find(undone,'^Ciao Ada$') is not None
        tap(undone,':id/mail_redo_tool$')
        body=screen('redo-text')
        assert find(body,'• Ciao Ada') is not None
        record('UNDO AND REDO PASS')
        tap(body,':id/mail_attach_tool$')
        attach=screen('attachments-menu')
        assert find(attach,'Attach file|Attach a file') is not None
        check_anchor(body,attach,':id/mail_attach_tool$','Attach file|Attach a file')
        sh('input','keyevent','BACK')
        time.sleep(1)
        area=screen('after-attach-menu')
        tap(area,':id/mail_photos_tool$')
        picker=screen('photo-library',4)
        assert any('photopicker' in n.get('package','').lower() or 'providers.media' in n.get('package','').lower() or 'documentsui' in n.get('package','').lower() for n in picker.iter('node'))
        sh('input','keyevent','BACK')
        body=screen('back-from-photos',3)
        assert find(body,'• Ciao Ada') is not None
        record('ATTACHMENT MENU AND PHOTO PICKER PASS')
        minimize(body)
        root=screen('minimized',6)
        tap(root,'^Prova$')
        saved=screen('saved-again',4)
        assert find(saved,'• Ciao Ada') is not None
        tap(saved,':id/message_content$')
        time.sleep(1)
        sh('input','keyevent','KEYCODE_MOVE_END')
        sh('input','text','.%svolevo%ssapere%sse%smartedi')
        rewrite=screen('rewrite-input',2)
        tap(rewrite,':id/mail_text_tool$')
        tap(screen('tools-again'),'^Writing tools$')
        corrected=screen('corrected',2)
        assert find(corrected,'Volevo sapere se martedì') is not None
        tap(corrected,'^Polish$')
        polite=screen('polite')
        assert find(polite,'Vorrei sapere se martedì') is not None
        tap(polite,'^Replace$')
        saved=screen('polished',2)
        assert find(saved,'Vorrei sapere se martedì') is not None
        record('PROOFREAD POLISH AND REPLACE PASS')
        tap(saved,':id/mail_more_tool$')
        more=screen('editor-menu')
        tap(more,'^Delete draft$')
        confirm=screen('confirm-delete',2)
        choices=[n for n in confirm.iter('node') if n.get('text')=='Delete draft' and n.get('clickable')=='true']
        if choices:sh('input','tap',*xy(choices[-1]))
        inbox=screen('after-delete',6)
        assert find(inbox,'Programma numero') is not None and find(inbox,'^Prova$') is None
        assert not Path('/tmp/fixture-envelope').exists()
        record('DRAFT DELETE PASS')
        return
    if 'files' in sys.argv:
        import email,email.policy,base64
        sh('am','start','-W','-n','it.antlook.attachmentfixture/.Share')
        share=screen('share-files',6)
        assert find(share,'Allegati') is not None
        tap(share,':id/to$')
        sh('input','text','file@example.test')
        sh('input','keyevent','KEYCODE_ENTER')
        ready=screen('share-addressed',2)
        tap(ready,':id/send$|^Send$')
        screen('share-sent',6)
        for _ in range(20):
            if Path('/tmp/fixture-envelope').exists():break
            time.sleep(1)
        msg=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
        assert 'FILE@EXAMPLE.TEST' in Path('/tmp/fixture-envelope').read_text()
        attached={p.get_filename():p.get_payload(decode=True) for p in msg.walk() if p.get_filename()}
        assert attached['allegato.txt']==b'Canale di prova',list(attached)
        assert attached['foto.png']==base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        assert any(b'https://example.test/agenda' in (p.get_payload(decode=True) or b'') for p in msg.walk())
        record('SMTP FILE IMAGE AND LINK PASS')
        return
    if 'gestures' in sys.argv:
        tap(root,'^Filter messages,')
        filtered=screen('filtered',2)
        assert find(filtered,'Programma numero 00') is not None
        assert find(filtered,'Programma numero 01') is None, 'Read message in unread filter'
        tap(filtered,'^Filtered by$')
        filters=screen('filter-panel')
        assert find(filters,'^Filters$') is not None
        sh('input','keyevent','BACK')
        time.sleep(1)
        tap(filtered,'^Turn off filters$')
        root=screen('reset',2)
        assert find(root,'Programma numero 01') is not None
        record('FILTER PASS')
        def subjects(tree):
            return [v.get('text') for v in tree.iter('node') if v.get('text','').startswith('Programma numero')]
        before=subjects(root)
        assert before[1].endswith("01")
        y=xy(find(root,'Programma numero 01'))[1]
        sh('input','swipe',125,y,485,y,490)
        screen('swipe-partial')
        sh('input','swipe',535,y,1045,y,440)
        changed=screen('marked-unread',2)
        assert subjects(changed)[:3]==before[:3], 'Unexpected change to arrival order'
        assert find(changed,'Unread · 14') is not None, 'Read state unchanged'
        record('PARTIAL SWIPE AND ARRIVAL ORDER PASS')
        root=changed
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',1070,y,517,y+4,430)
        screen('swipe-left')
        sh('input','swipe',400,1330,408,835,510)
        sh('input','swipe',400,700,400,1280,530)
        root=screen('after-scroll')
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',175,y,539,y,430)
        screen('swipe-right')
        sh('input','tap',334,y)
        shortcuts=screen('quick-reminder')
        assert find(shortcuts,'Scegli data e ora|Later|Tonight|Stasera') is not None, 'Right tray did not open reminder'
        sh('input','keyevent','BACK')
        time.sleep(1)
        record('QUICK REMINDER PASS')
        sh('input','swipe',380,1400,375,860,510)
        sh('input','swipe',380,680,385,1320,530)
        root=screen('swipe-reset')
        x,y=xy(find(root,'Programma numero'))
        sh('input','swipe',x,y,x,y,830)
        actions=screen('actions')
        assert find(actions,'Ricordamelo|Remind me') is not None, 'Missing message actions'
        if find(actions,'Ricordamelo|Remind me') is not None:
            tap(actions,'Ricordamelo|Remind me')
            when=screen('remind')
            if find(when,'più tardi|later|ora e data|data e ora') is not None:
                tap(when,'più tardi|later|ora e data|data e ora')
                cal=screen('calendar')
                assert find(cal,'Ricordamelo|Remind me') is not None, 'Missing date chooser'
                record('REMINDER CARD PASS')
        sh('input','keyevent','BACK')
        root=screen('list-return')
        if find(root,'Programma numero') is None or find(root,'Ricordamelo|Remind me') is not None:
            stop()
            launch()
            root=screen('list-reload')
        x,y=xy(find(root,'Programma numero 02'))
        sh('input','swipe',x,y,x,y,830)
        more=screen('brand-actions')
        tap(more,'^Forward$|^Inoltra$')
        forwarding=screen('forward',4)
        assert find(forwarding,'Programma numero 02') is not None and find(forwarding,':id/to$') is not None
        record('FORWARD EDITOR PASS')
        record('GESTURES PASS')
        return
    tap(root,'Programma numero')
    root=screen('closed-reader',7)
    assert find(root,':id/mail_language$') is not None, 'Missing English suggestion'
    def controls(tree):
        left=find(tree,':id/mail_digest$')
        right=find(tree,':id/mail_language$')
        assert left is not None and right is not None
        a,b=[list(map(int,re.findall(r'\d+',view.get('bounds')))) for view in (left,right)]
        assert a[1::2]==b[1::2] and a[2]<=b[0],(a,b)
    controls(root)
    record('READING BAR ALIGNMENT PASS')
    tap(root,'^More options$')
    options=screen('reading-tools')
    assert find(options,'Translate to Italian') is not None
    sh('input','keyevent','BACK')
    time.sleep(1)
    tap(root,':id/mail_digest$')
    digest=screen('digest',2)
    assert 'meeting' in find(digest,':id/mail_excerpt$').get('text','').lower()
    assert find(digest,':id/mail_overview_label$') is not None
    assert '×' not in find(digest,':id/mail_excerpt$').get('text','')
    controls(digest)
    record('INLINE SUMMARY PASS')
    tap(digest,':id/mail_digest$')
    time.sleep(1)
    tap(root,':id/mail_language$')
    translated=screen('translation',12)
    assert find(translated,':id/mail_excerpt$') is not None, 'Translation did not open'
    for i in range(12):
        result=find(translated,':id/mail_excerpt$').get('text','')
        if not re.search(r'Preparing|Translating',result):break
        translated=screen('translation-progress',5)
    assert 'Translation options' not in result
    record('INLINE TRANSLATION '+('MODEL UNAVAILABLE' if re.search('unavailable|Preparing|Translating',result) else 'OUTPUT '+result[:120]))
    tap(translated,':id/mail_language$')
    time.sleep(1)
    for n,w,h,mode in [('open',2448,1848,'yes'),('vertical',1848,2448,'no'),('closed',1248,1972,'yes')]:
        resize(w,h,mode)
        root=screen(n+'-reading',2)
        assert find(root,'Programma numero|Programma della giornata') is not None
        if n=='open':
            controls(root)
            def slots(tree):
                return [x.get('text') for x in tree.iter('node') if x.get('text','').startswith('Programma numero') and xy(x)[0]<920][:3]
            order=slots(root)
            assert order==['Programma numero 00','Programma numero 01','Programma numero 02'],order
            y=xy(find(root,'Programma numero 01'))[1]
            sh('input','swipe',115,y,375,y+105,390)
            screen('open-drift')
            sh('input','swipe',480,y,815,y+51,420)
            changed=screen('open-swiped',3)
            assert slots(changed)==order and find(changed,'unread, Anna Rossi') is not None
            assert find(changed,':id/mail_language$') is not None
            tap(changed,'Programma numero 02')
            nextmail=screen('open-selected',5)
            assert slots(nextmail)==order and find(nextmail,'unread, Netflix') is None
            record('OPEN PANE SWIPE DRIFT RESUME AND ORDER PASS')
    sh('input','keyevent','BACK')
    root=screen('back-inbox')
    if find(root,'Programma numero') is None:
        launch()
        root=screen('return-inbox')
    tap(root,'^Compose$|^Componi$|^Scrivi$|^Nuovo messaggio$')
    root=screen('compose',3)
    root=focus_subject(root,'compose')
    sh('input','text','Weekend')
    root=screen('subject')
    tap(root,':id/message_content$')
    sh('input','text','Promemoria')
    root=screen('body')
    tap(root,':id/mail_attach_tool$')
    menu=screen('signature-menu')
    tap(menu,'^Insert signature$')
    form=screen('signature-editor',2)
    entry=next(n for n in form.iter('node') if 'EditText' in n.get('class',''))
    sh('input','tap',*xy(entry))
    time.sleep(1)
    sh('input','keycombination','KEYCODE_CTRL_LEFT','KEYCODE_A')
    sh('input','text','FirmaAntlook21')
    form=screen('signature-filled')
    assert find(form,'FirmaAntlook21') is not None
    tap(form,'Save and insert')
    root=screen('signature-inserted',3)
    assert find(root,'FirmaAntlook21') is not None
    signature=find(root,':id/(upper|lower)_signature$')
    assert signature is not None
    def edges(node):return list(map(int,re.findall(r'\d+',node.get('bounds'))))
    marker=edges(signature)
    message=edges(find(root,':id/message_content$'))
    assert abs(marker[0]-message[0])<=1 and marker[1]>=message[3], 'Signature outside composer column'
    if find(root,':id/reply_to_expander$') is None or marker[3]>edges(find(root,':id/mail_attach_tool$'))[1]:
        assert 'mInputShown=true' in sh('dumpsys','input_method')
        sh('input','keyevent','BACK')
        root=screen('signature-no-keyboard',2)
        assert find(root,'FirmaAntlook21') is not None
    record('SIGNATURE INSERT PASS')
    sender=find(root,':id/reply_to_expander$')
    recipient=find(root,':id/recipient_expander$')
    assert sender is not None and recipient is not None
    assert abs(xy(sender)[0]-xy(recipient)[0])<=1, 'Mismatched disclosure arrows'
    record('ALIGNMENT PASS')
    resize(2448,1848,'yes')
    root=screen('opened-composer',2)
    check_compose_edges(root)
    assert find(root,'FirmaAntlook21') is not None, 'Signature not visible after opening Fold'
    record('SIGNATURE VISIBLE ON RESIZE PASS')
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    minimize(root)
    root=screen('draft',5)
    assert find(root,'Weekend') is not None
    tap(root,'^Compose$')
    second=screen('second-compose',2)
    second=focus_subject(second,'second')
    sh('input','text','Viaggio')
    time.sleep(1)
    minimize(second)
    stack=screen('stack',6)
    tap(stack,'^2 drafts$')
    choices=screen('choose-draft')
    assert find(choices,'Weekend') is not None and find(choices,'Viaggio') is not None
    record('DRAFT STACK PASS')
    tap(choices,'Weekend')
    root=screen('restored',4)
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    assert find(root,'FirmaAntlook21') is not None, 'Missing signature on draft recovery'
    record('DRAFT PASS')
    tap(root,':id/to$')
    addresses=['uno@example.test','due@example.test']
    for i,address in enumerate(addresses):
        sh('input','text',address)
        typed=screen('typed-'+str(i))
        assert address in find(typed,':id/to$').get('text',''), 'Input not delivered'
        sh('input','keyevent','KEYCODE_ENTER')
        root=screen('first-chip' if i==0 else 'recipients',2)
        displayed=find(root,':id/to$').get('text','').replace(' ','').rstrip(',')
        assert displayed==','.join(addresses[:i+1]), 'Unexpected recipients before sending: '+displayed
    x,y=xy(find(root,':id/send$|^Send$'))
    sh('input','swipe',x,y,x,y,850)
    actions=screen('send-options')
    when=find(actions,'Invia più tardi|Send later')
    assert when is not None
    discard=find(actions,'^Delete draft$')
    assert discard is not None and xy(when)[1]<xy(discard)[1]
    assert not Path('/tmp/fixture-envelope').exists()
    record('LONG PRESS OPTIONS NO SEND PASS')
    tap(actions,'Invia più tardi|Send later')
    later=screen('later')
    assert find(later,'Invia più tardi|Send later') is not None
    assert not Path('/tmp/fixture-envelope').exists()
    sh('input','keyevent','BACK')
    root=screen('later-canceled')
    record('LONG PRESS SEND LATER PASS')
    tap(root,':id/send$|^Send$')
    after=screen('sent',5)
    for i in range(12):
        if Path('/tmp/fixture-envelope').exists():break
        time.sleep(1)
    assert 'Weekend' in Path('/tmp/fixture-message').read_text(errors='replace')
    dest=Path('/tmp/fixture-envelope').read_text()
    assert 'UNO@EXAMPLE.TEST' in dest and 'DUE@EXAMPLE.TEST' in dest, dest
    record('SMTP TWO RECIPIENTS PASS')
    import email, email.policy
    sent=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
    message=sent.get_body(preferencelist=('plain','html')).get_content()
    assert message.count('FirmaAntlook21')==1, 'Expected exactly one signature in restored draft'
    record('SIGNATURE DRAFT AND SMTP PASS')
try:
    test()
finally:
    (d/'isolate-log.txt').write_text(sh('logcat','-d','-t','600','*:W'))
    crash=sh('logcat','-b','crash','-d')
    (d/'flow-crash.txt').write_text(crash)
    assert 'FATAL EXCEPTION' not in crash and 'Fatal signal' not in crash
).get('checked')=='false', 'Switch should turn off immediately'
        record('PHOTO SWITCH OFF PASS')
        sh('input','keyevent','BACK')
        time.sleep(2)
        stop()
        launch()
        compact=screen('compact-list',3)
        assert find(compact,'Programma numero 00') is not None
        assert find(compact,':id/contact_picture$') is None
        assert find(compact,':id/contact_picture_click_area$') is None
        record('COMPACT LIST AFTER RESTART PASS')
        tap(compact,'^Navigate up$')
        drawer=screen('compact-drawer')
        tap(drawer,'^Settings$')
        settings=screen('list-settings-again',2)
        tap(settings,'^Sender photos in list$')
        settings=screen('list-photos-on')
        tap(settings,'^Profile photo$')
        options=screen('photo-options')
        assert find(options,'Import from Microsoft') is None
        sh('mkdir','-p','/sdcard/Pictures')
        sh('cp','/sdcard/flow.png','/sdcard/Pictures/synthetic.png')
        sh('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file:///sdcard/Pictures/synthetic.png')
        time.sleep(2)
        tap(options,'Choose from gallery')
        picker=screen('picker',3)
        image=find(picker,':id/icon_thumbnail$|:id/photo_thumbnail$|^Photo taken|^Photo,|^Photo taken on')
        assert image is not None, 'Synthetic image missing from Android picker'
        sh('input','tap',*xy(image))
        selected=screen('selected',4)
        if find(selected,'^Add$|^Done$|^Select$') is not None and find(selected,'^Navigate up$') is None and find(selected,'^Profile photo$') is None:
            tap(selected,'^Add$|^Done$|^Select$')
            time.sleep(3)
        stop()
        launch()
        home=screen('home-photo')
        tap(home,'^Navigate up$')
        drawer=screen('photo-reloaded',3)
        assert find(home,':id/contact_picture$') is not None
        tap(drawer,'^Settings$')
        tap(screen('photo-settings',2),'^Profile photo$')
        settings=screen('photo-reset')
        tap(settings,'^Restore initials$')
        time.sleep(2)
        assert '.jpg' not in sh('ls','/data/data/'+pkg+'/files/account_avatars')
        record('GALLERY IMPORT AND RESET PASS')
        return
    if 'pdf' in sys.argv:
        tap(root,'Programma numero 00')
        message=screen('pdf-message',4)
        tap(message,':id/view_all_attachments$|^View$')
        document=screen('pdf-first',5)
        assert find(document,'Page 1 of 2') is not None, 'First PDF page unavailable'
        tap(document,'^Next page$')
        page2=screen('pdf-second',2)
        assert find(page2,'Page 2 of 2') is not None
        resize(2448,1848,'yes')
        opened=screen('pdf-fold',4)
        assert find(opened,'Page 2 of 2') is not None, 'Page lost on resize'
        tap(opened,'^Previous page$')
        first=screen('pdf-fold-first',2)
        assert find(first,'Page 1 of 2') is not None
        record('PDF PAGES AND RESIZE PASS')
        tap(first,'^Save a copy$')
        create=screen('pdf-save',4)
        assert find(create,'programma.pdf') is not None
        tap(create,'^Save$')
        preview=screen('pdf-back',4)
        assert find(preview,'Open with') is not None
        original=Path('/tmp/antlook-programma.pdf').read_bytes()
        copy=subprocess.check_output(['adb','exec-out','cat','/sdcard/Download/programma.pdf'],timeout=20)
        assert copy == original and copy.startswith(b'%PDF-'), 'PDF copy differs'
        record('PDF SAVE BYTE MATCH PASS')
        tap(preview,'^Open with')
        chooser=screen('pdf-open-with',3)
        assert find(chooser,'Page 1 of 2') is None
        packages={n.get('package','') for n in chooser.iter('node')}
        assert find(chooser,'programma.pdf') is not None or 'android' in packages
        record('PDF DOCUMENT PICKER AND CHOOSER PASS '+str(sorted(packages)))
        return
    if 'selection' in sys.argv:
        channel_lines=sh('dumpsys','notification','--noredact').splitlines()
        assert any('messages_channel_'+uid in line and 'NotificationChannel{' in line and 'mImportance=4' in line and 'mDeleted=true' not in line for line in channel_lines),'No high importance channel for this new mailbox'
        record('NEW MAIL HIGH IMPORTANCE PASS')
        for mode,w,h,night in [('closed',1248,1972,'no'),('open',2448,1848,'yes')]:
            resize(w,h,night)
            base=screen(mode+'-list',3)
            if find(base,'^Select$') is not None:
                tap(base,'^Select$')
            else:
                tap(base,'^More options$')
                menu=screen(mode+'-edit-menu')
                tap(menu,'^Select$')
            edit=screen(mode+'-selection')
            assert find(edit,'^Select all$') is not None and find(edit,'^Done$') is not None
            assert find(edit,'^Voice search$') is None
            one=xy(find(edit,'Programma numero 00'))[1]
            three=xy(find(edit,'Programma numero 02'))[1]
            sh('input','swipe',110,one,110,three,620)
            chosen=screen(mode+'-range',2)
            assert find(chosen,'^3 selected$') is not None,'Expected three checked rows'
            tap(chosen,'^More$')
            options=screen(mode+'-edit-menu')
            tap(options,'^Select all$')
            every=screen(mode+'-every')
            tap(every,'^More$')
            options=screen(mode+'-options')
            tap(options,'^Deselect all$')
            clear=screen(mode+'-clear')
            assert find(clear,'^Select all$') is not None
            tap(clear,'Programma numero 01')
            changed=screen(mode+'-one')
            assert find(changed,'^1 selected$') is not None
            if mode=='closed':tap(changed,'^Done$')
            else:sh('input','keyevent','BACK')
            restored=screen(mode+'-restored')
            assert find(restored,'^Voice search$') is not None and find(restored,'^Deselect all$') is None
            record('SELECTION RANGE, ALL, CLEAR, EXIT PASS '+mode)
        shortcuts=sh('dumpsys','shortcut')
        assert 'mail-compose' in shortcuts and 'mail-unread' in shortcuts
        stop()
        sh('am','start','-W','-a',pkg+'.COMPOSE','-n',pkg+'/com.fsck.k9.activity.MessageHomeActivity')
        draft=screen('shortcut-compose',4)
        check_compose_edges(draft)
        assert find(draft,':id/message_content$') is not None
        record('HOME SHORTCUT PASS')
        return
    if 'glass' in sys.argv:
        for mode,night in [('light','no'),('dark','yes')]:
            resize(1248,1972,night)
            base=screen(mode+'-base',3)
            tap(base,'^More options$')
            menu=screen(mode+'-overflow')
            tap(menu,'^Sort by')
            nested=screen(mode+'-sort')
            assert find(nested,'Date|Arrival|Sender') is not None
            sh('input','keyevent','BACK')
            time.sleep(1)
            tap(base,'^Filter messages,')
            filtered=screen(mode+'-filtered',2)
            tap(filtered,'^Filtered by$')
            filters=screen(mode+'-filters')
            header=find(filters,'^Filters$')
            assert header is not None
            x,y=xy(header)
            # Pause partway through dragging the title. Capture only this synthetic mailbox.
            proc=subprocess.Popen(['adb','shell','input','swipe',str(x),str(y),str(x),str(y+1280),'5400'])
            try:
                for step in (1,2):
                    time.sleep(1.7)
                    (d/(mode+'-pull-'+str(step)+'.png')).write_bytes(subprocess.check_output(['adb','exec-out','screencap','-p'],timeout=12))
            finally:
                assert proc.wait(timeout=12)==0
            closed=screen(mode+'-released',2)
            assert find(closed,'^Filters$') is None and find(closed,'^Turn off filters$') is not None
            tap(closed,'^Turn off filters$')
            time.sleep(2)
            record(mode+' MENU SUBMENU AND DRAG PASS')
        return
    if 'editing' in sys.argv:
        tap(root,'^Voice search$')
        permission=screen('mic-permission',2)
        if find(permission,':id/permission_deny_button$') is not None:
            tap(permission,':id/permission_deny_button$')
        fallback=screen('mic-declined',3)
        assert find(fallback,'^Search$') is not None and find(fallback,'^Google$') is None
        record('MIC PERMISSION FALLBACK PASS')
        stop()
        launch()
        root=screen('restart')
        tap(root,'^Compose$')
        root=screen('new-draft',3)
        root=focus_subject(root,'editing')
        sh('input','text','Prova')
        root=screen('editing-subject')
        tap(root,':id/message_content$')
        sh('input','text','ciao%s%sAda')
        root=screen('text-draft')
        check_compose_edges(root)
        tap(root,':id/mail_text_tool$')
        tools=screen('text-tools')
        def check_anchor(before, menu, button, last):
            top=int(re.findall(r'\d+',find(before,button).get('bounds'))[1])
            gap=top-xy(find(menu,last))[1]
            assert 0<gap<180, 'Menu is not directly above editor dock: '+str(gap)
            record('EDITOR ANCHOR PASS '+last+' gap='+str(gap))
        check_anchor(root,tools,':id/mail_text_tool$','Fix spacing')
        assert find(tools,'^Capitalize sentences$') is not None, 'Sentence case missing above IME'
        tap(tools,'^Writing tools$')
        check=screen('proofread',2)
        assert find(check,'^Ciao Ada$') is not None
        tap(check,'^Polish$')
        polish=screen('polish')
        tap(polish,'^Original text$')
        original=screen('original-text')
        assert any(node.get('text')=='ciao  Ada' for node in original.iter('node'))
        tap(original,'^Cancel$')
        unedited=screen('cancel-edit',2)
        assert any(node.get('text')=='ciao  Ada' for node in unedited.iter('node'))
        record('WRITING PREVIEW CANCEL PASS')
        tap(unedited,':id/message_content$')
        time.sleep(1)
        tap(screen('ime-again'),':id/mail_text_tool$')
        tools=screen('case-options')
        tap(tools,'^Capitalize sentences$')
        cased=screen('sentence-case',2)
        assert any(node.get('text')=='Ciao  Ada' for node in cased.iter('node'))
        record('SENTENCE CASE WITH IME PASS')
        tap(cased,':id/mail_text_tool$')
        tools=screen('text-spacing')
        tap(tools,'Fix spacing')
        fixed=screen('fixed-text',2)
        assert find(fixed,'^Ciao Ada$') is not None
        tap(fixed,':id/mail_text_tool$')
        tools=screen('text-list')
        tap(tools,'Bulleted list')
        body=screen('bullets')
        assert find(body,'• Ciao Ada') is not None
        record('TEXT TOOLS PASS')
        tap(body,':id/mail_undo_tool$')
        undone=screen('undo-text')
        assert find(undone,'^Ciao Ada$') is not None
        tap(undone,':id/mail_redo_tool$')
        body=screen('redo-text')
        assert find(body,'• Ciao Ada') is not None
        record('UNDO AND REDO PASS')
        tap(body,':id/mail_attach_tool$')
        attach=screen('attachments-menu')
        assert find(attach,'Attach file|Attach a file') is not None
        check_anchor(body,attach,':id/mail_attach_tool$','Attach file|Attach a file')
        sh('input','keyevent','BACK')
        time.sleep(1)
        area=screen('after-attach-menu')
        tap(area,':id/mail_photos_tool$')
        picker=screen('photo-library',4)
        assert any('photopicker' in n.get('package','').lower() or 'providers.media' in n.get('package','').lower() or 'documentsui' in n.get('package','').lower() for n in picker.iter('node'))
        sh('input','keyevent','BACK')
        body=screen('back-from-photos',3)
        assert find(body,'• Ciao Ada') is not None
        record('ATTACHMENT MENU AND PHOTO PICKER PASS')
        minimize(body)
        root=screen('minimized',6)
        tap(root,'^Prova$')
        saved=screen('saved-again',4)
        assert find(saved,'• Ciao Ada') is not None
        tap(saved,':id/message_content$')
        time.sleep(1)
        sh('input','keyevent','KEYCODE_MOVE_END')
        sh('input','text','.%svolevo%ssapere%sse%smartedi')
        rewrite=screen('rewrite-input',2)
        tap(rewrite,':id/mail_text_tool$')
        tap(screen('tools-again'),'^Writing tools$')
        corrected=screen('corrected',2)
        assert find(corrected,'Volevo sapere se martedì') is not None
        tap(corrected,'^Polish$')
        polite=screen('polite')
        assert find(polite,'Vorrei sapere se martedì') is not None
        tap(polite,'^Replace$')
        saved=screen('polished',2)
        assert find(saved,'Vorrei sapere se martedì') is not None
        record('PROOFREAD POLISH AND REPLACE PASS')
        tap(saved,':id/mail_more_tool$')
        more=screen('editor-menu')
        tap(more,'^Delete draft$')
        confirm=screen('confirm-delete',2)
        choices=[n for n in confirm.iter('node') if n.get('text')=='Delete draft' and n.get('clickable')=='true']
        if choices:sh('input','tap',*xy(choices[-1]))
        inbox=screen('after-delete',6)
        assert find(inbox,'Programma numero') is not None and find(inbox,'^Prova$') is None
        assert not Path('/tmp/fixture-envelope').exists()
        record('DRAFT DELETE PASS')
        return
    if 'files' in sys.argv:
        import email,email.policy,base64
        sh('am','start','-W','-n','it.antlook.attachmentfixture/.Share')
        share=screen('share-files',6)
        assert find(share,'Allegati') is not None
        tap(share,':id/to$')
        sh('input','text','file@example.test')
        sh('input','keyevent','KEYCODE_ENTER')
        ready=screen('share-addressed',2)
        tap(ready,':id/send$|^Send$')
        screen('share-sent',6)
        for _ in range(20):
            if Path('/tmp/fixture-envelope').exists():break
            time.sleep(1)
        msg=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
        assert 'FILE@EXAMPLE.TEST' in Path('/tmp/fixture-envelope').read_text()
        attached={p.get_filename():p.get_payload(decode=True) for p in msg.walk() if p.get_filename()}
        assert attached['allegato.txt']==b'Canale di prova',list(attached)
        assert attached['foto.png']==base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        assert any(b'https://example.test/agenda' in (p.get_payload(decode=True) or b'') for p in msg.walk())
        record('SMTP FILE IMAGE AND LINK PASS')
        return
    if 'gestures' in sys.argv:
        tap(root,'^Filter messages,')
        filtered=screen('filtered',2)
        assert find(filtered,'Programma numero 00') is not None
        assert find(filtered,'Programma numero 01') is None, 'Read message in unread filter'
        tap(filtered,'^Filtered by$')
        filters=screen('filter-panel')
        assert find(filters,'^Filters$') is not None
        sh('input','keyevent','BACK')
        time.sleep(1)
        tap(filtered,'^Turn off filters$')
        root=screen('reset',2)
        assert find(root,'Programma numero 01') is not None
        record('FILTER PASS')
        def subjects(tree):
            return [v.get('text') for v in tree.iter('node') if v.get('text','').startswith('Programma numero')]
        before=subjects(root)
        assert before[1].endswith("01")
        y=xy(find(root,'Programma numero 01'))[1]
        sh('input','swipe',125,y,485,y,490)
        screen('swipe-partial')
        sh('input','swipe',535,y,1045,y,440)
        changed=screen('marked-unread',2)
        assert subjects(changed)[:3]==before[:3], 'Unexpected change to arrival order'
        assert find(changed,'Unread · 14') is not None, 'Read state unchanged'
        record('PARTIAL SWIPE AND ARRIVAL ORDER PASS')
        root=changed
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',1070,y,517,y+4,430)
        screen('swipe-left')
        sh('input','swipe',400,1330,408,835,510)
        sh('input','swipe',400,700,400,1280,530)
        root=screen('after-scroll')
        y=xy(find(root,'Programma numero'))[1]
        sh('input','swipe',175,y,539,y,430)
        screen('swipe-right')
        sh('input','tap',334,y)
        shortcuts=screen('quick-reminder')
        assert find(shortcuts,'Scegli data e ora|Later|Tonight|Stasera') is not None, 'Right tray did not open reminder'
        sh('input','keyevent','BACK')
        time.sleep(1)
        record('QUICK REMINDER PASS')
        sh('input','swipe',380,1400,375,860,510)
        sh('input','swipe',380,680,385,1320,530)
        root=screen('swipe-reset')
        x,y=xy(find(root,'Programma numero'))
        sh('input','swipe',x,y,x,y,830)
        actions=screen('actions')
        assert find(actions,'Ricordamelo|Remind me') is not None, 'Missing message actions'
        if find(actions,'Ricordamelo|Remind me') is not None:
            tap(actions,'Ricordamelo|Remind me')
            when=screen('remind')
            if find(when,'più tardi|later|ora e data|data e ora') is not None:
                tap(when,'più tardi|later|ora e data|data e ora')
                cal=screen('calendar')
                assert find(cal,'Ricordamelo|Remind me') is not None, 'Missing date chooser'
                record('REMINDER CARD PASS')
        sh('input','keyevent','BACK')
        root=screen('list-return')
        if find(root,'Programma numero') is None or find(root,'Ricordamelo|Remind me') is not None:
            stop()
            launch()
            root=screen('list-reload')
        x,y=xy(find(root,'Programma numero 02'))
        sh('input','swipe',x,y,x,y,830)
        more=screen('brand-actions')
        tap(more,'^Forward$|^Inoltra$')
        forwarding=screen('forward',4)
        assert find(forwarding,'Programma numero 02') is not None and find(forwarding,':id/to$') is not None
        record('FORWARD EDITOR PASS')
        record('GESTURES PASS')
        return
    tap(root,'Programma numero')
    root=screen('closed-reader',7)
    assert find(root,':id/mail_language$') is not None, 'Missing English suggestion'
    def controls(tree):
        left=find(tree,':id/mail_digest$')
        right=find(tree,':id/mail_language$')
        assert left is not None and right is not None
        a,b=[list(map(int,re.findall(r'\d+',view.get('bounds')))) for view in (left,right)]
        assert a[1::2]==b[1::2] and a[2]<=b[0],(a,b)
    controls(root)
    record('READING BAR ALIGNMENT PASS')
    tap(root,'^More options$')
    options=screen('reading-tools')
    assert find(options,'Translate to Italian') is not None
    sh('input','keyevent','BACK')
    time.sleep(1)
    tap(root,':id/mail_digest$')
    digest=screen('digest',2)
    assert 'meeting' in find(digest,':id/mail_excerpt$').get('text','').lower()
    assert find(digest,':id/mail_overview_label$') is not None
    assert '×' not in find(digest,':id/mail_excerpt$').get('text','')
    controls(digest)
    record('INLINE SUMMARY PASS')
    tap(digest,':id/mail_digest$')
    time.sleep(1)
    tap(root,':id/mail_language$')
    translated=screen('translation',12)
    assert find(translated,':id/mail_excerpt$') is not None, 'Translation did not open'
    for i in range(12):
        result=find(translated,':id/mail_excerpt$').get('text','')
        if not re.search(r'Preparing|Translating',result):break
        translated=screen('translation-progress',5)
    assert 'Translation options' not in result
    record('INLINE TRANSLATION '+('MODEL UNAVAILABLE' if re.search('unavailable|Preparing|Translating',result) else 'OUTPUT '+result[:120]))
    tap(translated,':id/mail_language$')
    time.sleep(1)
    for n,w,h,mode in [('open',2448,1848,'yes'),('vertical',1848,2448,'no'),('closed',1248,1972,'yes')]:
        resize(w,h,mode)
        root=screen(n+'-reading',2)
        assert find(root,'Programma numero|Programma della giornata') is not None
        if n=='open':
            controls(root)
            def slots(tree):
                return [x.get('text') for x in tree.iter('node') if x.get('text','').startswith('Programma numero') and xy(x)[0]<920][:3]
            order=slots(root)
            assert order==['Programma numero 00','Programma numero 01','Programma numero 02'],order
            y=xy(find(root,'Programma numero 01'))[1]
            sh('input','swipe',115,y,375,y+105,390)
            screen('open-drift')
            sh('input','swipe',480,y,815,y+51,420)
            changed=screen('open-swiped',3)
            assert slots(changed)==order and find(changed,'unread, Anna Rossi') is not None
            assert find(changed,':id/mail_language$') is not None
            tap(changed,'Programma numero 02')
            nextmail=screen('open-selected',5)
            assert slots(nextmail)==order and find(nextmail,'unread, Netflix') is None
            record('OPEN PANE SWIPE DRIFT RESUME AND ORDER PASS')
    sh('input','keyevent','BACK')
    root=screen('back-inbox')
    if find(root,'Programma numero') is None:
        launch()
        root=screen('return-inbox')
    tap(root,'^Compose$|^Componi$|^Scrivi$|^Nuovo messaggio$')
    root=screen('compose',3)
    root=focus_subject(root,'compose')
    sh('input','text','Weekend')
    root=screen('subject')
    tap(root,':id/message_content$')
    sh('input','text','Promemoria')
    root=screen('body')
    tap(root,':id/mail_attach_tool$')
    menu=screen('signature-menu')
    tap(menu,'^Insert signature$')
    form=screen('signature-editor',2)
    entry=next(n for n in form.iter('node') if 'EditText' in n.get('class',''))
    sh('input','tap',*xy(entry))
    time.sleep(1)
    sh('input','keycombination','KEYCODE_CTRL_LEFT','KEYCODE_A')
    sh('input','text','FirmaAntlook21')
    form=screen('signature-filled')
    assert find(form,'FirmaAntlook21') is not None
    tap(form,'Save and insert')
    root=screen('signature-inserted',3)
    assert find(root,'FirmaAntlook21') is not None
    signature=find(root,':id/(upper|lower)_signature$')
    assert signature is not None
    def edges(node):return list(map(int,re.findall(r'\d+',node.get('bounds'))))
    marker=edges(signature)
    message=edges(find(root,':id/message_content$'))
    assert abs(marker[0]-message[0])<=1 and marker[1]>=message[3], 'Signature outside composer column'
    if find(root,':id/reply_to_expander$') is None or marker[3]>edges(find(root,':id/mail_attach_tool$'))[1]:
        assert 'mInputShown=true' in sh('dumpsys','input_method')
        sh('input','keyevent','BACK')
        root=screen('signature-no-keyboard',2)
        assert find(root,'FirmaAntlook21') is not None
    record('SIGNATURE INSERT PASS')
    sender=find(root,':id/reply_to_expander$')
    recipient=find(root,':id/recipient_expander$')
    assert sender is not None and recipient is not None
    assert abs(xy(sender)[0]-xy(recipient)[0])<=1, 'Mismatched disclosure arrows'
    record('ALIGNMENT PASS')
    resize(2448,1848,'yes')
    root=screen('opened-composer',2)
    check_compose_edges(root)
    assert find(root,'FirmaAntlook21') is not None, 'Signature not visible after opening Fold'
    record('SIGNATURE VISIBLE ON RESIZE PASS')
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    minimize(root)
    root=screen('draft',5)
    assert find(root,'Weekend') is not None
    tap(root,'^Compose$')
    second=screen('second-compose',2)
    second=focus_subject(second,'second')
    sh('input','text','Viaggio')
    time.sleep(1)
    minimize(second)
    stack=screen('stack',6)
    tap(stack,'^2 drafts$')
    choices=screen('choose-draft')
    assert find(choices,'Weekend') is not None and find(choices,'Viaggio') is not None
    record('DRAFT STACK PASS')
    tap(choices,'Weekend')
    root=screen('restored',4)
    assert find(root,'Weekend') is not None and find(root,'Promemoria') is not None
    assert find(root,'FirmaAntlook21') is not None, 'Missing signature on draft recovery'
    record('DRAFT PASS')
    tap(root,':id/to$')
    addresses=['uno@example.test','due@example.test']
    for i,address in enumerate(addresses):
        sh('input','text',address)
        typed=screen('typed-'+str(i))
        assert address in find(typed,':id/to$').get('text',''), 'Input not delivered'
        sh('input','keyevent','KEYCODE_ENTER')
        root=screen('first-chip' if i==0 else 'recipients',2)
        displayed=find(root,':id/to$').get('text','').replace(' ','').rstrip(',')
        assert displayed==','.join(addresses[:i+1]), 'Unexpected recipients before sending: '+displayed
    x,y=xy(find(root,':id/send$|^Send$'))
    sh('input','swipe',x,y,x,y,850)
    actions=screen('send-options')
    when=find(actions,'Invia più tardi|Send later')
    assert when is not None
    discard=find(actions,'^Delete draft$')
    assert discard is not None and xy(when)[1]<xy(discard)[1]
    assert not Path('/tmp/fixture-envelope').exists()
    record('LONG PRESS OPTIONS NO SEND PASS')
    tap(actions,'Invia più tardi|Send later')
    later=screen('later')
    assert find(later,'Invia più tardi|Send later') is not None
    assert not Path('/tmp/fixture-envelope').exists()
    sh('input','keyevent','BACK')
    root=screen('later-canceled')
    record('LONG PRESS SEND LATER PASS')
    tap(root,':id/send$|^Send$')
    after=screen('sent',5)
    for i in range(12):
        if Path('/tmp/fixture-envelope').exists():break
        time.sleep(1)
    assert 'Weekend' in Path('/tmp/fixture-message').read_text(errors='replace')
    dest=Path('/tmp/fixture-envelope').read_text()
    assert 'UNO@EXAMPLE.TEST' in dest and 'DUE@EXAMPLE.TEST' in dest, dest
    record('SMTP TWO RECIPIENTS PASS')
    import email, email.policy
    sent=email.message_from_bytes(Path('/tmp/fixture-message').read_bytes(),policy=email.policy.default)
    message=sent.get_body(preferencelist=('plain','html')).get_content()
    assert message.count('FirmaAntlook21')==1, 'Expected exactly one signature in restored draft'
    record('SIGNATURE DRAFT AND SMTP PASS')
try:
    test()
finally:
    (d/'isolate-log.txt').write_text(sh('logcat','-d','-t','600','*:W'))
    crash=sh('logcat','-b','crash','-d')
    (d/'flow-crash.txt').write_text(crash)
    assert 'FATAL EXCEPTION' not in crash and 'Fatal signal' not in crash
