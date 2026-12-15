"""Pembuat laporan PDF hasil benchmark (memakai reportlab)."""
from datetime import datetime
from io import BytesIO

import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

BIRU = colors.HexColor("#1F4E79")
BIRU_MUDA = colors.HexColor("#E8F0F8")
HIJAU = colors.HexColor("#D5EDDA")


def _cari(df, *kata):
    for c in df.columns:
        if all(k in str(c).lower() for k in kata):
            return c
    return None


def _pendek(nama):
    return str(nama).split(" (")[0]


def _angka(x, desimal=0):
    if pd.isna(x):
        return "-"
    teks = f"{x:,.{desimal}f}"
    return teks.replace(",", "_").replace(".", ",").replace("_", ".")


def _sel(v):
    """Format nilai sel untuk tabel data lengkap."""
    if isinstance(v, float):
        return _angka(v, 2)
    return str(v)


def _chart(judul, nama, nilai, lebar):
    d = Drawing(lebar, 170)
    d.add(String(0, 155, judul, fontName="Helvetica-Bold", fontSize=9))
    bc = VerticalBarChart()
    bc.x, bc.y, bc.width, bc.height = 45, 30, lebar - 60, 105
    bc.data = [nilai]
    bc.categoryAxis.categoryNames = nama
    bc.categoryAxis.labels.fontSize = 8
    bc.valueAxis.labels.fontSize = 7
    bc.valueAxis.valueMin = 0
    bc.bars[0].fillColor = BIRU
    bc.barLabelFormat = lambda v: _angka(v, 2 if max(nilai) < 100 else 0)
    bc.barLabels.fontSize = 7
    bc.barLabels.nudge = 6
    bc.bars.strokeColor = None
    d.add(bc)
    return d


def buat_pdf(df: pd.DataFrame) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4),
        leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        title="Laporan Benchmark Database Cloud untuk IoT",
    )
    lebar = doc.width
    ss = getSampleStyleSheet()
    judul = ParagraphStyle("J", parent=ss["Title"], fontSize=20, textColor=BIRU, alignment=0)
    h2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=BIRU, spaceBefore=10, spaceAfter=6)
    isi = ParagraphStyle("I", parent=ss["Normal"], fontSize=10, leading=14)
    kecil = ParagraphStyle("K", parent=ss["Normal"], fontSize=7, leading=9)
    kecil_b = ParagraphStyle("KB", parent=kecil, fontName="Helvetica-Bold", textColor=colors.white)

    c_plat = _cari(df, "platform")
    c_tulis = _cari(df, "tulis", "record/detik")
    c_conc = _cari(df, "concurrent", "record/detik")
    c_baca = _cari(df, "baca", "rata")
    c_p95 = _cari(df, "p95")
    c_agr = _cari(df, "agregasi", "rata")

    terbaru = df.groupby(c_plat, sort=False).tail(1).reset_index(drop=True) if c_plat else df.tail(1)

    s = [
        Paragraph("Laporan Benchmark Database Cloud untuk Aplikasi IoT", judul),
        Paragraph(
            f"Dibuat pada {datetime.now():%d-%m-%Y %H:%M} &nbsp;|&nbsp; "
            f"{len(df)} kali pengujian &nbsp;|&nbsp; {terbaru.shape[0]} platform", isi),
        Spacer(1, 8),
    ]

    # ---- Kesimpulan ----
    s.append(Paragraph("1. Kesimpulan", h2))
    if c_plat and len(terbaru) > 1:
        t = _pendek(terbaru.loc[terbaru[c_tulis].idxmax(), c_plat]) if c_tulis else None
        b = _pendek(terbaru.loc[terbaru[c_baca].idxmin(), c_plat]) if c_baca else None
        if t:
            s.append(Paragraph(f"Penyimpanan data paling cepat: <b>{t}</b>.", isi))
        if b:
            s.append(Paragraph(f"Pembacaan data paling cepat: <b>{b}</b>.", isi))
    else:
        s.append(Paragraph("Baru satu platform yang diuji, belum ada perbandingan antar platform.", isi))

    # ---- Tabel perbandingan ----
    s.append(Paragraph("2. Perbandingan antar platform (hasil terbaru)", h2))
    kolom = [
        ("Platform", c_plat, "teks", None),
        ("Simpan data (data/detik)", c_tulis, 0, "max"),
        ("Waktu baca rata-rata (ms)", c_baca, 2, "min"),
        ("Waktu baca p95 (ms)", c_p95, 2, "min"),
        ("Waktu ringkasan (ms)", c_agr, 2, "min"),
        ("Concurrent (data/detik)", c_conc, 0, "max"),
    ]
    kolom = [k for k in kolom if k[1]]
    head = [Paragraph(k[0], kecil_b) for k in kolom]
    rows = [head]
    for _, r in terbaru.iterrows():
        rows.append([
            Paragraph(_pendek(r[k[1]]), kecil) if k[2] == "teks" else _angka(r[k[1]], k[2])
            for k in kolom
        ])
    st = [
        ("BACKGROUND", (0, 0), (-1, 0), BIRU),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BIRU_MUDA]),
    ]
    if len(terbaru) > 1:  # sorot yang terbaik per kolom
        for j, k in enumerate(kolom):
            if k[3]:
                idx = terbaru[k[1]].idxmax() if k[3] == "max" else terbaru[k[1]].idxmin()
                st.append(("BACKGROUND", (j, idx + 1), (j, idx + 1), HIJAU))
    tb = Table(rows, colWidths=[lebar * 0.2] + [lebar * 0.8 / (len(kolom) - 1)] * (len(kolom) - 1), repeatRows=1)
    tb.setStyle(TableStyle(st))
    s.append(tb)
    if len(terbaru) > 1:
        s.append(Spacer(1, 4))
        s.append(Paragraph("Sel berwarna hijau menandakan platform terbaik pada kolom tersebut.", kecil))

    # ---- Grafik ----
    nama = [_pendek(x) for x in terbaru[c_plat]]
    charts = []
    if c_tulis:
        charts.append(_chart("Simpan data (data/detik), makin tinggi makin bagus", nama, list(terbaru[c_tulis]), lebar / 2 - 10))
    if c_baca:
        charts.append(_chart("Waktu baca rata-rata (ms), makin rendah makin bagus", nama, list(terbaru[c_baca]), lebar / 2 - 10))
    if charts:
        s.append(Paragraph("3. Grafik", h2))
        s.append(Table([charts], colWidths=[lebar / 2] * len(charts)))

    # ---- Istilah ----
    s.append(KeepTogether([
        Paragraph("4. Penjelasan istilah", h2),
        Paragraph("<b>Simpan data (throughput)</b>: jumlah data yang bisa disimpan database dalam 1 detik.", isi),
        Paragraph("<b>Waktu baca (latency)</b>: lama database menjawab satu permintaan baca, dalam milidetik (ms).", isi),
        Paragraph("<b>Waktu ringkasan (agregasi)</b>: lama database menghitung rekap, misalnya rata-rata nilai sensor.", isi),
        Paragraph("<b>p95</b>: 95% permintaan selesai lebih cepat dari angka ini (gambaran kondisi yang agak buruk).", isi),
        Paragraph("<b>Concurrent</b>: kecepatan simpan data saat banyak worker bekerja bersamaan.", isi),
    ]))

    # ---- Data lengkap ----
    s.append(Paragraph("5. Data lengkap semua pengujian", h2))
    rows = [[Paragraph(str(c), kecil_b) for c in df.columns]]
    for _, r in df.iterrows():
        rows.append([Paragraph(_sel(v), kecil) for v in r])
    tb = Table(rows, colWidths=[lebar / len(df.columns)] * len(df.columns), repeatRows=1)
    tb.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BIRU),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BIRU_MUDA]),
    ]))
    s.append(tb)

    def nomor(canvas, d):
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(landscape(A4)[0] - 1.5 * cm, 0.8 * cm, f"Halaman {d.page}")

    doc.build(s, onFirstPage=nomor, onLaterPages=nomor)
    return buf.getvalue()