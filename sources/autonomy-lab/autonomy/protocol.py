SCHEMA='Actions (one JSON object, no markdown): list(path), read(path), write(path,text), mkdir(path), move(source,destination), shell(command), observe(), click(x,y), type(text), key(key), scroll(amount), navigate(url), recall(query), remember(text), schedule(objective,delay_seconds), finish(message), ask(message). Use only allowed actions.'

def prompt(objective,obs,history,kind,personal=False):
    allowed='list read write mkdir move observe finish ask' if kind=='workspace' else 'list read write mkdir move shell observe click type key scroll navigate finish ask'
    if personal: allowed+=' recall remember schedule'
    return f'Objective: {objective}\nAllowed: {allowed}\nJSON only. Keys: action; list/read/mkdir: path; write: path,text; move: source,destination; shell: command; click: x,y; type: text; key: key; finish/ask: message.\nObservation: {obs[-2500:]}\nHistory: {history[-3500:]}\nNext action JSON: '

