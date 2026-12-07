"""
Ingestão de dados sintéticos do Paradise (validação funcional do pipeline).

"""
import argparse
import os
import random
import secrets
import sys
from datetime import datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Sao_Paulo")

VERSAO_TERMO = "1.0"


USUARIOS = [
    {"uid": "", "email": "paradise.teste4@exemplo.com", "perfil": "bom",
     "bebe": {"nome": "Aurora", "genero": "Feminino", "idade_semanas": 22}},
    {"uid": "", "email": "paradise.teste5@exemplo.com", "perfil": "irregular",
     "bebe": {"nome": "Theo", "genero": "Masculino", "idade_semanas": 40}},
    {"uid": "", "email": "paradise.teste6@exemplo.com", "perfil": "ruim",
     "bebe": {"nome": "Luna", "genero": "Feminino", "idade_semanas": 65}},
    {"uid": "", "email": "paradise.teste7@exemplo.com", "perfil": "curto",
     "bebe": {"nome": "Maya", "genero": "Feminino", "idade_semanas": 30}},
    {"uid": "", "email": "paradise.teste8@exemplo.com", "perfil": "regular",
     "bebe": {"nome": "Iris", "genero": "Feminino", "idade_semanas": 50}},
]

# Perfis de sono. Horários em (hora, minuto); durações em minutos como (média, desvio).
PERFIS = {
    # Rotina estável; banho + mamada + ruído branco antecedem a noite (padrão embutido).
    "bom": dict(
        sonecas=[(9, 0), (12, 30), (15, 45)], soneca_desvio=15, soneca_dur=(75, 15),
        noite_ini=(19, 45), noite_desvio=10, noite_dur=(600, 25), fragmenta=0.05,
        ativ_noite={"Banhar": 0.95, "Mamar": 0.95, "Ruído branco": 0.90},
        ativ_soneca={"Mamar": 0.70, "Ruído branco": 0.50}, brincar_dia=0.70),
    # Horários e durações variáveis; atividades sem relação com o sono.
    "irregular": dict(
        sonecas=[(9, 30), (14, 0)], soneca_desvio=40, soneca_dur=(60, 35),
        noite_ini=(20, 30), noite_desvio=75, noite_dur=(540, 80), fragmenta=0.25,
        ativ_noite={"Banhar": 0.50, "Mamar": 0.50, "Ruído branco": 0.50},
        ativ_soneca={"Mamar": 0.50, "Ruído branco": 0.30}, brincar_dia=0.60),
    # Noites curtas e fragmentadas, sonecas curtas, brincadeira antes da noite.
    "ruim": dict(
        sonecas=[(13, 0)], soneca_desvio=50, soneca_dur=(35, 15),
        noite_ini=(21, 30), noite_desvio=60, noite_dur=(420, 60), fragmenta=0.60,
        ativ_noite={"Banhar": 0.30, "Mamar": 0.80, "Brincar": 0.50, "Ruído branco": 0.20},
        ativ_soneca={"Mamar": 0.60, "Ruído branco": 0.10}, brincar_dia=0.50),
    # Horário noturno com variação moderada (desvio de 42 min), sem noites fragmentadas e
    # duração predominante "Normal": a regra RN017 espera "Regular" (desvio entre 30 e 60 min).
    "regular": dict(
        sonecas=[(9, 30), (13, 0)], soneca_desvio=15, soneca_dur=(70, 15),
        noite_ini=(20, 0), noite_desvio=42, noite_dur=(600, 30), fragmenta=0.0,
        ativ_noite={"Banhar": 0.60, "Mamar": 0.60, "Ruído branco": 0.40},
        ativ_soneca={"Mamar": 0.50, "Ruído branco": 0.30}, brincar_dia=0.60),
    "curto": dict(
        sonecas=[(8, 30), (10, 45), (13, 0), (15, 30)], soneca_desvio=20, soneca_dur=(20, 6),
        noite_ini=(20, 30), noite_desvio=15, noite_dur=(540, 40), fragmenta=0.10,
        ativ_noite={"Banhar": 0.60, "Mamar": 0.60, "Ruído branco": 0.20},
        ativ_soneca={"Mamar": 0.50, "Ruído branco": 0.10}, brincar_dia=0.50),
}

# Minutos em relação ao início do sono (ruído branco pode coincidir com a soneca).
OFFSET_MIN = {"Banhar": -50, "Mamar": -25, "Brincar": -40, "Ruído branco": 0}


# ------------------------------------------------------------------- geração
def combinar(dia, hm):
    return datetime.combine(dia, time(hm[0], hm[1]), tzinfo=TZ)


def desvio(rng, sigma):
    return timedelta(minutes=round(rng.gauss(0, sigma)))


def gerar_sonos(rng, p, dias, agora):
    hoje = agora.astimezone(TZ).date()
    brutos = []
    for i in range(dias, 0, -1):
        dia = hoje - timedelta(days=i)
        for hm in p["sonecas"]:
            ini = combinar(dia, hm) + desvio(rng, p["soneca_desvio"])
            dur = max(15, round(rng.gauss(*p["soneca_dur"])))
            brutos.append({"ini": ini, "fim": ini + timedelta(minutes=dur), "noite": False})
        ini = combinar(dia, p["noite_ini"]) + desvio(rng, p["noite_desvio"])
        dur = max(180, round(rng.gauss(*p["noite_dur"])))
        if rng.random() < p["fragmenta"]:
            d1 = round(dur * rng.uniform(0.4, 0.6))
            pausa = rng.randint(40, 90)
            brutos.append({"ini": ini, "fim": ini + timedelta(minutes=d1), "noite": True})
            ini2 = ini + timedelta(minutes=d1 + pausa)
            brutos.append({"ini": ini2, "fim": ini2 + timedelta(minutes=dur - d1), "noite": True})
        else:
            brutos.append({"ini": ini, "fim": ini + timedelta(minutes=dur), "noite": True})

    brutos.sort(key=lambda s: s["ini"])
    validos = []
    for s in brutos:
        if s["fim"] > agora:  # só sonos já finalizados (RN008)
            continue
        if validos and s["ini"] < validos[-1]["fim"] + timedelta(minutes=15):  # sem sobreposição
            continue
        validos.append(s)
    return validos


def gerar_atividades(rng, p, sonos, dias, agora):
    candidatas = []
    for s in sonos:
        probs = p["ativ_noite"] if s["noite"] else p["ativ_soneca"]
        for nome, prob in probs.items():
            if rng.random() < prob:
                candidatas.append((nome, s["ini"] + timedelta(minutes=OFFSET_MIN[nome])))
    hoje = agora.astimezone(TZ).date()
    for i in range(dias, 0, -1):
        dia = hoje - timedelta(days=i)
        if rng.random() < p["brincar_dia"]:
            candidatas.append(("Brincar", combinar(dia, (10, 45)) + desvio(rng, 20)))

    aceitas, vistos = [], set()
    for nome, t in sorted(candidatas, key=lambda c: c[1]):
        # MSG024: nada durante o sono, exceto ruído branco
        if nome != "Ruído branco" and any(s["ini"] <= t < s["fim"] for s in sonos):
            continue
        if (nome, t) in vistos:  # RN011
            continue
        vistos.add((nome, t))
        aceitas.append({"nome": nome, "dataHora": t})
    return aceitas


# ------------------------------------------------------------------ Firebase
def conectar(args):
    import firebase_admin
    from firebase_admin import credentials, firestore

    if not firebase_admin._apps:
        info = getattr(args, "info_chave", None)
        if info:
            cred = credentials.Certificate(info)  
        else:
            caminho = getattr(args, "chave", None) or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
            if not caminho or not os.path.isfile(caminho):
                sys.exit("Informe --chave, GOOGLE_APPLICATION_CREDENTIALS ou info_chave.")
            cred = credentials.Certificate(caminho)
        firebase_admin.initialize_app(cred)
    return firestore.client()


def gravar_em_lotes(db, operacoes):
    for i in range(0, len(operacoes), 400):
        lote = db.batch()
        for ref, dados in operacoes[i:i + 400]:
            lote.set(ref, dados)
        lote.commit()

def resolver_uid(u):
    """Retorna (uid, senha). Se a conta não existe, cria com uma senha aleatória."""
    if u.get("uid"):
        return u["uid"], None
        
    from firebase_admin import auth
    try:
        return auth.get_user_by_email(u["email"]).uid, None
    except auth.UserNotFoundError:
        senha_padrao = secrets.token_urlsafe(16)
        user_record = auth.create_user(
            email=u["email"], 
            password=senha_padrao
        )
        return user_record.uid, senha_padrao

# ------------------------------------------------------------------- comandos
def semear(args):
    agora = (datetime.fromisoformat(args.data_ref).replace(tzinfo=TZ)
         if getattr(args, "data_ref", None) else datetime.now(TZ))
    hoje = agora.date()
    db = None if args.simular else conectar(args)
    if db:
        from firebase_admin import firestore
        from google.cloud.firestore_v1.base_query import FieldFilter
    credenciais = []

    for idx, u in enumerate(USUARIOS):
        p = PERFIS[u["perfil"]]
        cfg = u["bebe"]
        rng = random.Random(args.seed + idx)
        bebe_doc, uid, nasc, dias = None, u.get("uid") or "SIMULADO", None, args.dias

        if db:
            uid, senha = resolver_uid(u)
            if senha:
                credenciais.append((u["email"], senha))
            achados = list(db.collection("bebes")
                           .where(filter=FieldFilter("paiId", "==", uid)).limit(1).stream())
            bebe_doc = achados[0] if achados else None
            if bebe_doc:
                nasc = bebe_doc.get("dataNascimento").astimezone(TZ)
        if nasc is None:
            nasc = combinar(hoje - timedelta(weeks=cfg["idade_semanas"]), (0, 0))

        # o histórico não pode começar antes do nascimento 
        dias = min(dias, (hoje - nasc.date()).days - 1)
        nome_bebe = bebe_doc.get("nome") if bebe_doc else cfg["nome"]
        print(f"\n{u['email']}  perfil={u['perfil']}  bebê={nome_bebe}")
        if dias < 7:
            print("  bebê muito novo para gerar histórico; pulando.")
            continue

        sonos = gerar_sonos(rng, p, dias, agora)
        atividades = gerar_atividades(rng, p, sonos, dias, agora)
        print(f"  {dias} dias | sonos: {len(sonos)} | atividades: {len(atividades)}")
        for s in sonos[:3]:
            print(f"  ex.: {s['ini']:%d/%m %H:%M} -> {s['fim']:%d/%m %H:%M}")
        if args.simular:
            continue

        ST = firestore.SERVER_TIMESTAMP
        ops = []
        if bebe_doc:
            bebe_id = bebe_doc.id
        else:
            ref = db.collection("bebes").document()
            bebe_id = ref.id
            ops.append((ref, {"nome": cfg["nome"], "genero": cfg["genero"],
                              "dataNascimento": nasc, "dataCadastro": ST, "paiId": uid}))
        cons = db.collection("consentimentos").document(uid)
        if not cons.get().exists:
            ops.append((cons, {"versaoTermo": VERSAO_TERMO, "aceitoEm": ST}))

        ja_tem = list(db.collection("sonecas")
                      .where(filter=FieldFilter("bebeId", "==", bebe_id)).limit(1).stream())
        if ja_tem:
            print("  bebê já possui sonecas; pulando (rode 'limpar' antes de repetir).")
            continue

        for s in sonos:
            ops.append((db.collection("sonecas").document(), {
                "paiId": uid, "bebeId": bebe_id, "criadoEm": ST, "atualizadoEm": ST,
                "inicio": s["ini"], "fim": s["fim"],
                "duracaoMinutos": int((s["fim"] - s["ini"]).total_seconds() // 60),
                "status": "FINALIZADO"}))
        for a in atividades:
            ops.append((db.collection("atividades").document(), {
                "paiId": uid, "bebeId": bebe_id, "nome": a["nome"],
                "dataHora": a["dataHora"], "atualizadoEm": ST}))
        gravar_em_lotes(db, ops)
        print(f"  gravado (bebeId={bebe_id})")

    if args.simular:
        print("\nSimulação concluída: nada foi gravado.")
    for email, senha in credenciais:
        print(f"Conta criada: {email}  senha: {senha}")


def limpar(args):
    from firebase_admin import firestore
    from google.cloud.firestore_v1.base_query import FieldFilter
    db = conectar(args)

    for u in USUARIOS:
        uid, _ = resolver_uid(u)
        for bebe in db.collection("bebes").where(filter=FieldFilter("paiId", "==", uid)).stream():
            for s in db.collection("sonecas").where(filter=FieldFilter("bebeId", "==", bebe.id)).stream():
                # exclusão lógica: a ingestão incremental enxerga a mudança
                s.reference.update({"status": "EXCLUIDO", "atualizadoEm": firestore.SERVER_TIMESTAMP})
            for a in db.collection("atividades").where(filter=FieldFilter("bebeId", "==", bebe.id)).stream():
                a.reference.delete()
        print(f"{u['email']}: sonecas e atividades removidas (conta e bebê preservados).")
    print("Sonecas EXCLUIDO saem da Bronze e do Firestore no próximo ciclo do job.")


def rodar(comando, info_chave=None, chave=None, dias=28, seed=42, simular=False, data_ref=None):
    """Entrada para notebooks: rodar('semear', info_chave=dict, simular=True)."""
    args = SimpleNamespace(info_chave=info_chave, chave=chave, dias=dias, seed=seed, simular=simular, data_ref=data_ref)
    {"semear": semear, "limpar": limpar}[comando](args)


def main():
    pai = argparse.ArgumentParser(add_help=False)
    pai.add_argument("--chave", help="caminho do JSON da chave de serviço")
    ap = argparse.ArgumentParser(description="Ingestão de dados sintéticos do Paradise")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("semear", parents=[pai])
    s.add_argument("--dias", type=int, default=28)
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--simular", action="store_true")
    s.add_argument("--data-ref", help="data de referência ISO, ex.: 2026-11-03T12:00:00")
    s.set_defaults(func=semear)
    c = sub.add_parser("limpar", parents=[pai])
    c.set_defaults(func=limpar)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
