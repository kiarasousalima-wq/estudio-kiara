"""Strict Federal result readers. Never infer digits or treat mirrors as CAIXA."""
from datetime import datetime
from html.parser import HTMLParser
import re
from kiara3.core import TZ

URLS = {
    "bicholoterias": "https://bicholoterias.com.br/resultado-loteria-federal/",
    "resultadofacil": "https://www.resultadofacil.com.br/loterias/federal",
}

class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","template","noscript"):self.hidden+=1
        if not self.hidden:self.parts.append(" ")
    def handle_endtag(self,tag):
        if tag in ("script","style","template","noscript"):
            self.hidden=max(0,self.hidden-1)
        if not self.hidden:self.parts.append(" ")
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)

def text_of(page):
    if not isinstance(page,str):raise ValueError("HTML inválido")
    p=Visible();p.feed(page);p.close()
    return " ".join("".join(p.parts).split())

def valid(contest, date, prizes, now):
    if type(contest) is not int or contest<1:raise ValueError("Concurso inválido")
    day=datetime.strptime(date,"%d/%m/%Y").replace(tzinfo=TZ)
    if day.date()>now.date():raise ValueError("Data futura")
    if not isinstance(prizes,list) or len(prizes)!=5 or not all(isinstance(v,str) and re.fullmatch(r"[0-9]{5,6}",v) for v in prizes):
        raise ValueError("Cinco bilhetes completos necessários")
    return contest,day,tuple(prizes)

def official(payload,now):
    if not isinstance(payload,dict) or payload.get("tipoJogo")!="LOTERIA_FEDERAL":raise ValueError("Modalidade inválida")
    return valid(payload["numero"],payload["dataApuracao"],payload["listaDezenas"],now)

def mirror_bicholoterias(page,now):
    text=text_of(page)
    header=re.search(r"Loteria Federal\s+(\d+)\s*[–—-]\s*Resultado de\s+(\d{2}/\d{2}/(?:\d{4}|\d{2}))(?!\d)",text,re.I)
    if not header:raise ValueError("Cabeçalho Federal ausente")
    contest=int(header[1]);date=header[2]
    if len(date)==8:date=date[:6]+"20"+date[6:]
    anchor=re.search(r"Resultado da Loteria Federal\s+"+str(contest)+r"(?!\d)",text[header.end():],re.I)
    if not anchor:raise ValueError("Quadro do concurso ausente")
    start=header.end()+anchor.end()
    section=re.split(r"Próximo sorteio|Como jogar|Perguntas frequentes",text[start:],maxsplit=1,flags=re.I)[0]
    pairs=re.findall(r"\b([1-5])\s*[º°]\s*Prêmio\s+([0-9]{5,6})(?!\d)\s+R\$",section,re.I)
    if [p[0] for p in pairs]!=list("12345"):raise ValueError("Posições Federal incompletas")
    return valid(contest,date,[p[1] for p in pairs],now)

def mirror_resultadofacil(page,now):
    text=text_of(page)
    header=re.search(r"Resultado da Loteria Federal:\s*Concurso\s+(\d+)",text,re.I)
    if not header:raise ValueError("Concurso Federal ausente")
    contest=int(header[1]);rest=text[header.end():]
    date=re.search(r"(\d{2}/\d{2}/\d{4})\s+Concurso\s+"+str(contest)+r"(?!\d)",rest,re.I)
    if not date:raise ValueError("Data Federal ausente")
    table=re.search(r"Destino\s+Bilhete\s+Prêmio",rest[date.end():],re.I)
    if not table:raise ValueError("Tabela Federal ausente")
    start=date.end()+table.end()
    section=re.split(r"Os sorteios|Resumo do concurso|Como jogar|Próximo sorteio",rest[start:],maxsplit=1,flags=re.I)[0]
    pairs=re.findall(r"\b([1-5])\s*[º°]\s+([0-9]{5,6})(?!\d)\s+R\$",section,re.I)
    if [p[0] for p in pairs]!=list("12345"):raise ValueError("Posições Federal incompletas")
    return valid(contest,date[1],[p[1] for p in pairs],now)

PARSERS={"caixa_federal":official,"bicholoterias":mirror_bicholoterias,"resultadofacil":mirror_resultadofacil}

def select(data,now,health):
    values={}
    for source,parser in PARSERS.items():
        key=source,"federal"
        if key not in data:continue
        try:values[source]=parser(data[key],now)
        except (ValueError,KeyError,TypeError):
            health[source+"/federal"]["status"]="formato não validado"
    official_value=values.get("caixa_federal")
    left=values.get("bicholoterias")
    right=values.get("resultadofacil")
    agreed=left if left and right and left==right else None
    if left and right and not agreed:
        for s in ("bicholoterias","resultadofacil"):
            health[s+"/federal"]["status"]="sem concordância"
    if official_value and (not agreed or official_value[1]>=agreed[1]):
        selected=official_value;sources=["CAIXA"];status="Fonte oficial CAIXA"
    elif agreed:
        selected=agreed;sources=["Bicho Loterias","Resultado Fácil"];status="Conferido em duas fontes não oficiais"
    else:return None
    contest,day,prizes=selected
    return {"game":"federal","label":"Federal · concurso "+str(contest),"date":day.strftime("%d/%m/%Y"),
            "draw_at":day.isoformat(),"prizes":list(prizes),"sources":sources,"status":status}

def conflicts(data,now):
    """Withdraw a previously confirmed draw only on explicit same-date disagreement.
    A valid official result for that date takes precedence over mirror disagreement.
    """
    values={}
    for source,parser in PARSERS.items():
        try:values[source]=parser(data[(source,"federal")],now)
        except (ValueError,KeyError,TypeError):continue
    l=values.get("bicholoterias");r=values.get("resultadofacil")
    o=values.get("caixa_federal")
    if l and r and l[1]==r[1] and l!=r and (not o or o[1]!=l[1]):
        return [["federal",l[1].isoformat()]]
    return []
