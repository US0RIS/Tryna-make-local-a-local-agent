import argparse,os,webbrowser,threading
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8765); p.add_argument('--data'); p.add_argument('--no-browser',action='store_true'); a=p.parse_args()
    if a.data: os.environ['AUTONOMY_DATA']=a.data
    if not a.no_browser: threading.Timer(2,lambda:webbrowser.open(f'http://127.0.0.1:{a.port}')).start()
    import uvicorn
    # Localhost only. No remote authentication has been implemented.
    uvicorn.run('autonomy.server:app',host='127.0.0.1',port=a.port)
