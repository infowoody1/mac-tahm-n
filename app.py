import streamlit as st
import pandas as pd

EV_AV, K = 60, 20
SEZONLAR = ["1516", "1617", "1718", "1819", "1920", "2021",
            "2122", "2223", "2324", "2425", "2526", "2627"]

def beklenen(a, b):
    return 1 / (1 + 10 ** ((b - a) / 400))

def guncelle(a, b, sonuc, k=K):
    e = beklenen(a, b)
    return a + k * (sonuc - e), b + k * ((1 - sonuc) - (1 - e))

@st.cache_data(ttl=6 * 3600)
def veri_yukle():
    parcalar = []
    for s in SEZONLAR:
        try:
            df = pd.read_csv(f"https://www.football-data.co.uk/mmz4281/{s}/T1.csv")
            df = df[["Date", "HomeTeam", "AwayTeam", "FTR"]].dropna()
            df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, format="mixed")
            parcalar.append(df)
        except Exception:
            pass
    return pd.concat(parcalar).drop_duplicates().sort_values("Date").reset_index(drop=True)

@st.cache_data(ttl=6 * 3600)
def modeli_kur():
    maclar = veri_yukle()
    puanlar, kayit = {}, []
    for i, m in maclar.iterrows():
        ev, dep = m["HomeTeam"], m["AwayTeam"]
        p_ev, p_dep = puanlar.get(ev, 1500), puanlar.get(dep, 1500)
        e = beklenen(p_ev + EV_AV, p_dep)
        if i >= 150:
            kayit.append((abs(e - 0.5), m["FTR"] == "D"))
        sonuc = {"H": 1, "D": 0.5, "A": 0}[m["FTR"]]
        y_ev, y_dep = guncelle(p_ev + EV_AV, p_dep, sonuc)
        puanlar[ev], puanlar[dep] = y_ev - EV_AV, y_dep

    kb = pd.DataFrame(kayit, columns=["fark", "d"])
    d = (kb[kb.fark < 0.1].d.mean(),
         kb[(kb.fark >= 0.1) & (kb.fark < 0.2)].d.mean(),
         kb[kb.fark >= 0.2].d.mean())

    son = maclar["Date"].max()
    yakin = maclar[maclar["Date"] > son - pd.Timedelta(days=365)]
    aktif = sorted(set(yakin["HomeTeam"]) | set(yakin["AwayTeam"]))
    return puanlar, d, son, aktif

def tahmin(puanlar, d, ev, dep):
    e = beklenen(puanlar[ev] + EV_AV, puanlar[dep])
    fark = abs(e - 0.5)
    pD = d[0] if fark < 0.1 else d[1] if fark < 0.2 else d[2]
    pH = max(e - 0.5 * pD, 0)
    pA = max(1 - e - 0.5 * pD, 0)
    t = pH + pD + pA
    return pH / t, pD / t, pA / t

st.title("⚽ Süper Lig Maç Tahmini")
st.caption("Elo tabanlı basit bir model. Öğrenme projesidir, bahis tavsiyesi değildir.")

puanlar, d, son_tarih, takimlar = modeli_kur()
st.caption(f"Veride son maç tarihi: {son_tarih:%d.%m.%Y}")

ev = st.selectbox("Ev sahibi", takimlar, index=0)
dep = st.selectbox("Deplasman", takimlar, index=1)

if ev == dep:
    st.warning("İki farklı takım seç.")
else:
    pH, pD, pA = tahmin(puanlar, d, ev, dep)
    c1, c2, c3 = st.columns(3)
    c1.metric(f"{ev} kazanır", f"%{pH * 100:.0f}")
    c2.metric("Beraberlik", f"%{pD * 100:.0f}")
    c3.metric(f"{dep} kazanır", f"%{pA * 100:.0f}")
    st.caption(f"Elo puanları: {ev} {puanlar[ev]:.0f} | {dep} {puanlar[dep]:.0f}")
