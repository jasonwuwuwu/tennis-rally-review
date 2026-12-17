"""One-click Windows entry point. Drop a local video on the program, or choose a file."""
from pathlib import Path
import os,sys,webbrowser,threading,queue,time
from autodraft import run,cli,REV

def enable_drop(root,open_file):
    if os.name!='nt':return
    import ctypes as c
    from ctypes import wintypes as wt
    WM_DROPFILES=0x0233; GWLP_WNDPROC=-4
    shell=c.WinDLL('shell32');user=c.WinDLL('user32',use_last_error=True)
    root.update_idletasks()
    hwnd=wt.HWND(int(root.wm_frame(),16))
    proc=c.WINFUNCTYPE(c.c_ssize_t,wt.HWND,wt.UINT,wt.WPARAM,wt.LPARAM)
    user.SetWindowLongPtrW.argtypes=[wt.HWND,c.c_int,c.c_void_p];user.SetWindowLongPtrW.restype=c.c_void_p
    user.CallWindowProcW.argtypes=[c.c_void_p,wt.HWND,wt.UINT,wt.WPARAM,wt.LPARAM];user.CallWindowProcW.restype=c.c_ssize_t
    shell.DragQueryFileW.argtypes=[wt.HANDLE,wt.UINT,wt.LPWSTR,wt.UINT]
    @proc
    def dispatch(window,msg,param,extra):
        if msg==WM_DROPFILES:
            try:
                buf=c.create_unicode_buffer(32768)
                if shell.DragQueryFileW(param,0,buf,len(buf)):root.after(1,open_file,buf.value)
            finally:shell.DragFinish(wt.HANDLE(param))
            return 0
        return user.CallWindowProcW(old,window,msg,param,extra)
    old=user.SetWindowLongPtrW(hwnd,GWLP_WNDPROC,dispatch)
    if not old:return
    root._drop_handler=(old,dispatch)
    shell.DragAcceptFiles(hwnd,True)

def launch(arg=None,test=False):
    import tkinter as tk
    from tkinter import filedialog,ttk
    if os.name=='nt':
        import ctypes
        try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError,OSError):pass
    root=tk.Tk();root.title('网球复盘  /  双模式')
    if os.name=='nt' and getattr(sys,'frozen',False):
        try:root.iconbitmap(sys.executable)
        except tk.TclError:pass
    bg='#091722';panel='#122738';edge='#294052';white='#f1f6fc';mut='#a3bbcc';lime='#d4fa74';sky='#86deff'
    font='Microsoft YaHei UI' if os.name=='nt' else 'sans-serif'
    root.configure(bg=bg);root.resizable(True,False)
    root.option_add('*Font',(font,10))
    body=tk.Frame(root,bg=bg,padx=27,pady=24);body.pack(fill='both',expand=True)
    header=tk.Frame(body,bg=bg);header.pack(fill='x')
    def label(parent,text,size=10,fg=white,bold=False,**opts):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=fg,anchor='w',font=(font,size,'bold' if bold else 'normal'),**opts)
    def button(frame,text,fn,primary=False):
        return tk.Button(frame,text=text,command=fn,bd=0,relief='flat',highlightthickness=0,cursor='hand2',bg=lime if primary else '#1b3549',
                         fg='#0b241c' if primary else white,activebackground='#bce970' if primary else '#294d62',activeforeground=bg if primary else white,
                         font=(font,11,'bold'),padx=18,pady=9,disabledforeground='#6292a4')
    icon=tk.Canvas(header,width=33,height=33,bg=bg,highlightthickness=0)
    icon.create_oval(1,1,32,32,fill=lime,outline=bg)
    for p in [(2,18,12,17,17,12,18,2),(15,31,16,21,21,16,31,15)]:icon.create_line(*p,fill=bg,width=2,smooth=True)
    icon.pack(side='left',padx=(0,9))
    label(header,'网球复盘',17,white,True).pack(side='left')
    label(header,'双模式   /   '+REV,9,mut).pack(side='right')
    label(body,'选择一段网球视频，自动跟踪球路、估算球速。',10,mut).pack(fill='x',pady=(9,19))
    card=tk.Frame(body,bg=panel,padx=20,pady=18,highlightbackground=edge,highlightthickness=1)
    card.pack(fill='x')
    title=label(card,'把原片拖到这里，或点击下方按钮',12,white,True)
    title.pack(fill='x')
    value=label(card,'推荐从底线后方拍摄，尽量保留两边场线。',10,mut)
    value.pack(fill='x',pady=(5,14))
    style=ttk.Style(root);style.theme_use('clam')
    style.configure('Rally.Horizontal.TProgressbar',troughcolor='#243e50',background=lime,borderwidth=0,lightcolor=lime,darkcolor=lime,thickness=7)
    progress=ttk.Progressbar(card,style='Rally.Horizontal.TProgressbar',length=445,maximum=100)
    progress.pack(fill='x')
    q=queue.Queue();busy=False;cancel=threading.Event();last=None
    fast=tk.BooleanVar(value=False);lite=tk.BooleanVar(value=False)
    def opt(text,v):
        return tk.Checkbutton(opts,text=text,variable=v,bg=bg,fg=mut,font=(font,10),activebackground=bg,activeforeground=lime,cursor='hand2',selectcolor='#213f50',highlightthickness=0)
    opts=tk.Frame(body,bg=bg);opts.pack(fill='x',pady=13)
    o1=opt('快速模式',fast);o1.pack(side='left')
    o2=opt('不内嵌视频',lite)
    buttons=tk.Frame(body,bg=bg);buttons.pack(fill='x',pady=(1,11))
    hint=label(body,'全程在本机运行。原片不变，结果另存。',9,mut,wraplength=485,justify='left')
    hint.pack(fill='x')
    def choose():
        if busy:return
        f=filedialog.askopenfilename(parent=root,title='选择本地练球或比赛视频',filetypes=[('视频文件','*.mp4 *.m4v *.mov *.webm *.avi *.mkv'),('全部文件','*.*')])
        if f:begin(f)
    def stop():
        if busy:cancel.set();value.config(text='正在停止分析…')
        elif last and last.exists():
            if os.name=='nt':os.startfile(str(last.parent))
            else:webbrowser.open(last.parent.as_uri())
    def begin(f):
        nonlocal busy
        if busy:return
        p=Path(f)
        if not p.is_file() or p.suffix.lower() not in {'.mp4','.mov','.m4v','.mkv','.avi','.webm','.wmv','.mpg','.mpeg','.mts','.ts'}:
            hint.config(text='请选择常见格式的本地视频文件。',fg='#ffc189');return
        busy=True;cancel.clear();progress['value']=0
        for item in [btn,o1,o2]:item.config(state='disabled')
        action.config(state='normal',text='停止分析')
        name=p.name if len(p.name)<=31 else p.name[:14]+'…'+p.name[-14:]
        title.config(text=name,fg=white);value.config(text='正在准备本地模型',fg=mut)
        hint.config(text='可以继续使用电脑。完成后会自动打开复盘页。',fg=mut)
        isfast=fast.get();islite=lite.get()
        def worker():
            try:
                def send(num,text):q.put(('live',num,text))
                try:target=run(p,progress=send,cancel=cancel,fast=isfast,lite=islite)
                except PermissionError:
                    target=run(p,Path.home()/'TennisReviews'/(p.stem[:54]+'_网球复盘'),progress=send,cancel=cancel,fast=isfast,lite=islite)
                q.put(('result',target))
            except InterruptedError:q.put(('stop',))
            except Exception as exc:q.put(('error',str(exc)[:160] or type(exc).__name__))
        threading.Thread(target=worker,daemon=True).start()
    btn=button(buttons,'选择视频并分析',choose,True);btn.pack(side='left')
    action=button(buttons,'打开结果目录',stop);action.config(state='disabled');action.pack(side='right')
    def refresh():
        nonlocal last,busy
        while not q.empty():
            item=q.get_nowait()
            if item[0]=='live':
                if not cancel.is_set():
                    progress['value']=item[1];value.config(text=item[2])
                continue
            busy=False;btn.config(state='normal',text='再选一段视频');o1.config(state='normal');o2.config(state='normal')
            if item[0]=='result':
                last=item[1];progress['value']=100
                title.config(text='复盘已就绪',fg=lime);value.config(text='顶部可切换精简版和专业版。')
                hint.config(text='已保存到 '+str(last.parent),fg=sky)
                try:webbrowser.open(last.as_uri())
                except Exception:pass
            elif item[0]=='stop':
                progress['value']=0;title.config(text='已停止');value.config(text='原片未改动。');hint.config(text='可以重新选择视频。')
            else:
                progress['value']=0;title.config(text='未完成分析',fg='#ffbf83');value.config(text='请检查原片和解压目录，再试一次。');hint.config(text=item[1],fg='#ffbf83')
            action.config(text='打开结果目录',state='normal' if last else 'disabled')
        root.after(110,refresh)
    def close():
        if busy:cancel.set();root.after(240,close)
        else:root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);root.update_idletasks()
    root.minsize(root.winfo_reqwidth(),root.winfo_reqheight())
    try:enable_drop(root,begin)
    except (AttributeError,ValueError,OSError):pass
    refresh()
    if arg:root.after(160,begin,arg)
    if test:root.withdraw();root.after(400,root.destroy)
    root.mainloop()

if __name__=='__main__':
    argv=sys.argv[1:]
    if '--test-gui' in argv:launch(test=True)
    elif '--cli' in argv or any(a.startswith('--') for a in argv):
        if '--cli' in argv:argv.remove('--cli')
        try:cli(argv)
        except Exception as exc:
            if sys.stderr is not None:raise
            if '--out' in argv:
                try:
                    import datetime
                    out=Path(argv[argv.index('--out')+1])
                    out.mkdir(parents=True,exist_ok=True)
                    with (out/('分析错误_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.txt')).open('x',encoding='utf-8-sig') as fp:
                        fp.write(type(exc).__name__+' '+str(exc))
                except (OSError,IndexError):pass
            sys.exit(1)
    else:launch(argv[0] if argv else None)

