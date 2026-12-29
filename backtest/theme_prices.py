"""
Theme stock prices - run once from GitHub Actions ("Theme stock prices" workflow).

Downloads daily open / high / low / close / volume from Yahoo for the theme stocks, so that
buying a theme's stocks can be compared with buying its ETF.
Prices are adjusted for splits and dividends.

Outputs (backtest/output/):
  theme_open.csv.gz, theme_high.csv.gz, theme_low.csv.gz, theme_close.csv.gz, theme_volume.csv.gz
  theme_prices_meta.json    what was downloaded and which tickers are missing
"""
import datetime as dt
import json
import os
import sys
import time

import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
OUT = os.path.join(ROOT, "backtest", "output")
START = "2020-10-01"
BATCH = 50
FIELDS = ["Open", "High", "Low", "Close", "Volume"]

TICKERS = sorted(set("""
SPY
A AA AAL AAPL ABAT ABBV ABNB ABT ACHR ACI ACIW ACLS ACN ADBE ADC ADI ADM ADSK ADT ADTN AEIS AEM AEP
AES AEVA AFRM AG AGCO AGRO AI AIOT AKAM ALB ALGT ALK ALLE ALLY ALNY ALRM ALT AMAT AMBA AMD AME AMGN
AMH AMKR AMR AMSC AMT AMTX AMWL AMZN ANDE ANET ANF AOS APA APD APH APP APPF APTV AR ARAY ARCB ARCT
ARE AREC ARLO ARLP ARM ARQQ ASAN ASML ASPN ASTS ASX ATI ATLX ATOM AU AUID AUR AVAV AVGO AWK AWR AWRE
AXON AXP AZN B BA BABA BAH BALL BALY BAX BB BBAI BBY BDX BE BEAM BEEM BEP BEPC BG BHP BIDU BIIB BIO
BIOX BIRD BKD BKKT BKR BKSY BKYI BLDP BLK BLKB BLNK BMBL BMY BNED BNTX BODI BP BRBR BRK-B BRKR BRX
BRZE BSX BSY BTDR BTU BVN BWA BWXT BXP BYD BYND CACI CALM CAMT CARR CART CAT CBOE CBUS CCI CCJ CDE
CDLR CDNA CDNS CECO CEG CELH CENX CEVA CF CGC CGNX CHD CHDN CHGG CHKP CHPT CHRW CHTR CHWY CIEN CIFR
CL CLF CLH CLMT CLNE CLNN CLSK CMC CMCSA CME CMI CMPS CNH CNI CNR COHR COHU COIN COLD COP CORZ COST
COUR CP CPNG CPRI CPRT CQP CRM CRNC CRON CRS CRSP CRSR CRTO CRWD CSCO CSGP CSIQ CSX CTGO CTVA CUZ
CVNA CVS CVSA CVX CW CWCO CWEN CWST CWT CXDO CZR D DAC DAL DAN DAR DASH DAVE DBX DCBO DCI DD DDD DDI
DDOG DE DECK DELL DFTX DGII DGX DHR DINO DIS DKNG DLO DLR DNA DNN DOC DOCN DOCS DOCU DOLE DQ DSP DT
DTE DUK DUOL DV DVN DXCM E EBAY ECL EFX EGHT EGP EHC EL ELS EMR ENB ENLT ENPH ENS ENSG ENVX EOG EOSE
EPD EPRT EQIX EQNR EQT ERIC ERII ERO ESTC ET ETN ETOR ETR ETSY EVER EVGO EVH EVLV EW EXC EXE EXEL
EXK EXPD EXTR F FANG FATE FCEL FCPT FCX FDS FDX FF FFIV FIG FISV FLNC FLUT FLY FMC FNV FORM FOUR
FROG FRSH FRT FSLR FSLY FTEK FTI FTNT FWRD GD GDRX GE GEHC GENI GERN GEV GEVO GFI GFL GFS GH GHC
GHRS GILD GIS GLPI GLW GM GMED GNK GNRC GOOGL GPCR GPN GPRE GRMN GSAT GSL GTLB GWRE GXO HAIN HAL
HCAT HCC HD HEI HELP HIMS HIPO HIW HL HLF HLN HLT HNRG HON HOOD HPE HPQ HQY HR HRL HSAI HST HSY HTOO
HUBB HUBG HUBS HUCK HUT HWM HXL HYFM IBKR IBM ICE IDN ILMN IMMR INGR INOD INSE INTC INTU INVH INVZ
IONQ IOT IPX IQV IRDM IREN IRM IRTC ISRG ITRI JAZZ JBHT JBS JCI JD JKS JNJ JOBY JPM KEX KEYS KGC KHC
KIM KLAC KMI KNX KO KOPN KR KRC KRG KTOS KVHI LAC LAES LAR LAUR LCID LDOS LEA LEU LEVI LFST LH LHX
LI LIN LINC LITE LKQ LLY LMND LMT LNG LNN LNZA LOCL LOGI LQDA LRCX LRN LSCC LSF LSPD LSTR LULU LUNR
LUV LUXE LVS LXFR LYFT M MA MAA MAC MANH MAR MARA MATX MBLY MCHP MCO MDB MDLZ MDT MELI MESO META
METC MGA MGM MGNI MH MITK MKTX MMM MNDY MNST MNTK MNTS MOD MOS MP MPC MPT MPWR MQ MRAM MRCY MRK MRNA
MRVL MSCI MSEX MSFT MSI MSTR MTA MTCH MTLS MU MVST NATR NB NBTX NDAQ NEE NEM NET NEXT NFLX NGG NGVC
NHI NICE NIO NKE NMG NNDM NNN NOC NOK NOV NOVT NOW NPWR NRG NRGV NSC NTAP NTES NTGR NTLA NTNX NTR
NTRA NU NUE NUS NVDA NVEC NVO NVT NVTS NXE NXPI NXT O OC ODFL OHI OII OKE OKLO OKTA OLN OMCL ON ONDS
ONTO OPAL ORA ORCL ORLY OSCR OSK OTLY OUST OXY PAA PAAS PACB PANW PATH PCAR PCOR PD PDD PDFS PEB
PECO PEG PENN PEP PFE PFGC PG PHR PI PINS PK PL PLD PLTK PLTR PLUG PNR POWI PPC PPG PPL PRCT PRDO
PRLB PRVA PSN PSNY PSO PSX PTC PTEN PTON PUBM PWR PYPL QBTS QCOM QDEL QLYS QS QUBT R RACE RBLX RCAT
RDDT RDW REAL REG REGN RELX RENT REX REXR REZI RGLD RGTI RH RHP RIO RIOT RIVN RKLB RL RMBS RMD RNG
RNW ROK ROOT ROP RPD RRX RSG RSI RTX RUN RXRX RXT S SAIA SAIL SANA SAP SBAC SBLK SBRA SBSW SCCO SCHW
SEDG SEER SERV SES SFIX SFM SGHC SGML SHEL SHOP SIG SIMO SIRI SJM SKIL SKT SKYD SLB SLDP SLG SLQT
SMCI SMPL SMR SMTC SN SNAP SNDK SNDR SNOW SNPS SO SOFI SON SONO SONY SOUN SPCB SPCE SPCX SPG SPGI
SPIR SPOT SPWR SQM SRAD SRE SSYS ST STAG STEM STKH STLD STM STX SUI SVM SWKS SYK SYM SYNA SYY T TAL
TBCH TDC TDG TDOC TDUP TDY TE TEAM TECK TEL TEM TENB TER TFII TFPM TGT THRM TLN TLRY TME TMO TMUS
TNDM TNGX TOST TPR TRI TRMB TRNO TROW TRU TRUP TSAT TSLA TSM TSN TTD TTE TTWO TW TWLO TWST TXG TXN
TXT TYL U UAA UAL UAN UAVS UBER UE UEC UI UMC UMH UNFI UNH UNIT UNP UPS UPST URG USAR USFD UTI UUUU
V VALE VECO VEEV VFC VFF VIAV VICI VIRT VISN VITL VKTX VLO VLTO VNO VRSK VRT VRTX VSAT VST VTEX VTR
VUZI VZ W WAB WAY WBX WCN WDAY WDC WELL WERN WHR WIX WLY WM WMB WMG WMT WNC WOLF WPM WRBY WT WTRG
WTS WWR XEL XIFR XMTR XOM XPEV XPO XRX XYL XYZ YOU ZBH ZBRA ZIM ZM ZS
""".split()))


def log(*a):
    print(*a, flush=True)


def fetch(batch, end):
    """One batch -> {field: DataFrame date x ticker}; tickers without data are dropped."""
    df = yf.download(batch, start=START, end=end, auto_adjust=True, progress=False,
                     threads=True, group_by="column")
    if df is None or df.empty:
        return {}
    if not isinstance(df.columns, pd.MultiIndex):
        df.columns = pd.MultiIndex.from_product([df.columns, batch[:1]])
    good = df["Close"].dropna(axis=1, how="all").columns
    return {f: df[f][good] for f in FIELDS} if len(good) else {}


def run(tickers, end, size, wait):
    parts = {f: [] for f in FIELDS}
    for k in range(0, len(tickers), size):
        batch = tickers[k:k + size]
        for attempt in range(3):
            try:
                got = fetch(batch, end)
                break
            except Exception as e:
                log(f"  batch at {k}: attempt {attempt + 1} failed ({e})")
                got = {}
                time.sleep(wait * 5 * (attempt + 1))
        for f in got:
            parts[f].append(got[f])
        log(f"  {min(k + size, len(tickers))}/{len(tickers)}")
        time.sleep(wait)
    return parts


def main(wait=2):
    os.makedirs(OUT, exist_ok=True)
    end = dt.date.today().isoformat()
    log(f"{len(TICKERS)} tickers, {START} -> {end} (end excluded)")
    parts = run(TICKERS, end, BATCH, wait)
    have = {c for d in parts["Close"] for c in d.columns}
    missing = [t for t in TICKERS if t not in have]
    if missing:
        log(f"second try for {len(missing)} tickers")
        again = run(missing, end, 10, wait)
        for f in FIELDS:
            parts[f] += again[f]
    if not parts["Close"]:
        sys.exit("Nothing downloaded: Yahoo is probably limiting requests. Run it again later.")

    data = {}
    for f in FIELDS:
        d = pd.concat(parts[f], axis=1)
        d = d.loc[:, ~d.columns.duplicated()].sort_index(axis=1).sort_index()
        d.index = pd.to_datetime(d.index).tz_localize(None).normalize()
        d.index.name = "date"
        data[f] = d
    missing = [t for t in TICKERS if t not in data["Close"]]
    if "SPY" in missing or len(missing) > 0.1 * len(TICKERS):
        sys.exit(f"{len(missing)} tickers missing: not saving a partial file. Run it again later.")

    days = data["Close"].index[data["Close"]["SPY"].notna()]
    for f in FIELDS:
        data[f].loc[days].to_csv(os.path.join(OUT, f"theme_{f.lower()}.csv.gz"),
                                 float_format="%.0f" if f == "Volume" else "%.6g")
    with open(os.path.join(OUT, "theme_prices_meta.json"), "w") as h:
        json.dump({"built": dt.datetime.now(dt.timezone.utc).isoformat(), "days": len(days),
                   "first_day": str(days[0].date()), "last_day": str(days[-1].date()),
                   "tickers": int(data["Close"].shape[1]), "missing": missing}, h, indent=1)
    log(f"done: {len(days)} days, {data['Close'].shape[1]} tickers, missing: {missing}")


if __name__ == "__main__":
    main()
