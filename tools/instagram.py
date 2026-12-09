"""Publica o Reel do dia no Instagram pela API oficial (login do Instagram).
Uso:  python3 tools/instagram.py teste      -> só confere o token e mostra a legenda (não publica)
      python3 tools/instagram.py publicar   -> publica o Reel de hoje, se ainda não tiver publicado
Precisa da variável de ambiente IG_TOKEN (guardada como segredo no GitHub).
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error
sys.path.insert(0, os.path.dirname(__file__))
from build import pick_dose

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://graph.instagram.com/v23.0"
SITE = "dosedobem.com.br"
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
TAGS_TEMA = {"meio-ambiente": "#meioambiente", "ambiente": "#meioambiente", "ciencia": "#ciência",
             "ciência": "#ciência", "saude": "#saúde", "saúde": "#saúde", "educacao": "#educação",
             "educação": "#educação", "animais": "#animais"}
BRT = datetime.timezone(datetime.timedelta(hours=-3))


def legenda(data):
    """Legenda do Reel: lista da dose, quantas mais tem no site, pergunta e 3 a 5 hashtags."""
    day = datetime.date.fromisoformat(data["atualizado"])
    dose = pick_dose(data["noticias"])
    wd = day.weekday()
    dia = ("o " if wd >= 5 else "a ") + DIAS[wd] + ("" if wd >= 5 else "-feira")
    lines = "\n".join(f"{i+1}. {n['titulo']}" for i, n in enumerate(dose))
    mais = len(data["noticias"]) - len(dose)
    chamada = (f"Tem mais {mais} notícias boas hoje, todas com a fonte original." if mais > 0
               else "Leia todas com a fonte original.")
    tags = ["#notíciasboas", "#boasnotícias", "#bomdia", "#dosedobem"]
    extra = TAGS_TEMA.get(str(dose[0].get("categoria", "")).lower())
    tags.append(extra or "#otimismo")
    return (f"☀️ Bom dia! {len(dose)} notícias boas para começar {dia}:\n\n{lines}\n\n"
            f"{chamada} Link na bio 👆 {SITE}\n\nQual delas te alegrou mais? Conta aqui 💛\n\n" + " ".join(tags))


TOKEN_FB = os.environ.get("IG_TOKEN", "").startswith("EAA")  # token de usuário do sistema (login unificado)
HOST = "https://graph.facebook.com/v23.0" if TOKEN_FB else API
IG_ID = os.environ.get("IG_USER_ID", "me")  # id da conta do Instagram (obrigatório com token EAA)


def call(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    body = urllib.parse.urlencode(params).encode()
    url = f"{HOST}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + body.decode())
    else:
        req = urllib.request.Request(url, data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Erro da API do Instagram ({e.code}): {e.read().decode()[:500]}")


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "teste"
    data = json.load(open(os.path.join(ROOT, "noticias.json")))
    texto = legenda(data)
    me = call("GET", IG_ID, fields="username,media_count")
    print(f"Conta: @{me.get('username')} ({me.get('media_count')} posts)")
    hoje = datetime.datetime.now(BRT).date()
    if modo == "checar":  # só diz se o Reel de hoje já saiu (para o robô não refazer o vídeo à toa)
        feito = any(datetime.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(BRT).date() == hoje
                    and "#dosedobem" in (m.get("caption") or "")
                    for m in call("GET", f"{IG_ID}/media", fields="timestamp,caption", limit=5).get("data", []))
        print("FEITO=1" if feito or data["atualizado"] != hoje.isoformat() else "FEITO=0")
        return
    if modo != "publicar":
        print("Modo teste: nada foi publicado.\n\nLegenda de hoje:\n" + texto)
        return
    if data["atualizado"] != hoje.isoformat():
        print(f"Notícias ainda são de {data['atualizado']}; hoje é {hoje}. Não publiquei.")
        return
    recentes = call("GET", f"{IG_ID}/media", fields="timestamp,caption", limit=5).get("data", [])
    for m in recentes:
        t = datetime.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(BRT).date()
        if t == hoje and "#dosedobem" in (m.get("caption") or ""):
            print("O Reel de hoje já foi publicado. Nada a fazer.")
            return
    video = f"https://{SITE}/social/reel.mp4?v={hoje.isoformat()}"
    c = call("POST", f"{IG_ID}/media", media_type="REELS", video_url=video, caption=texto,
             share_to_feed="true", thumb_offset="2600")
    cid = c["id"]
    for _ in range(60):  # até 10 minutos
        st = call("GET", cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit(f"O Instagram recusou o vídeo: {st}")
        time.sleep(10)
    else:
        raise SystemExit("O Instagram demorou demais para processar o vídeo.")
    pub = call("POST", f"{IG_ID}/media_publish", creation_id=cid)
    print(f"Publicado! id {pub.get('id')}")


if __name__ == "__main__":
    main()
