"""Tampilan hasil benchmark: versi simpel di atas, versi lengkap di bawah."""
import pandas as pd
import streamlit as st

try:
    from laporan import buat_pdf
except ImportError:  # reportlab belum terinstal
    buat_pdf = None


def _cari(df, *kata):
    """Cari kolom yang namanya memuat semua kata kunci (tidak peka huruf besar/kecil)."""
    for c in df.columns:
        nama = str(c).lower()
        if all(k in nama for k in kata):
            return c
    return None


def _angka(x, desimal=0):
    teks = f"{x:,.{desimal}f}"
    return teks.replace(",", "_").replace(".", ",").replace("_", ".")


def _pendek(nama):
    """'SQLite (lokal, untuk latihan)' -> 'SQLite'"""
    return str(nama).split(" (")[0]


def _chart(terbaru, c_plat, kolom, nama):
    st.bar_chart(pd.Series(terbaru[kolom].values, index=terbaru[c_plat].map(_pendek), name=nama))


def tampilkan_hasil(df):
    """df: DataFrame hasil benchmark (satu baris = satu kali run)."""
    c_plat = _cari(df, "platform")
    c_tulis = _cari(df, "tulis", "record/detik")
    c_conc = _cari(df, "concurrent")
    c_baca = _cari(df, "baca", "rata")
    c_p95 = _cari(df, "p95")
    c_agr = _cari(df, "agregasi", "rata")

    # Hasil terbaru untuk tiap platform
    terbaru = df.groupby(c_plat, sort=False).tail(1).reset_index(drop=True) if c_plat else df.tail(1)

    # ===================== VERSI SIMPEL =====================
    st.subheader("Ringkasan hasil")

    if buat_pdf:
        st.download_button(
            "Unduh laporan lengkap (PDF)",
            buat_pdf(df),
            "laporan_benchmark.pdf",
            "application/pdf",
            type="primary",
        )
    else:
        st.warning("Fitur PDF butuh library reportlab. Jalankan: pip install reportlab")

    if c_plat and len(terbaru) > 1:
        kalimat = []
        if c_tulis:
            n = terbaru.loc[terbaru[c_tulis].idxmax(), c_plat]
            kalimat.append(f"**{_pendek(n)}** paling cepat menyimpan data")
        if c_baca:
            n = terbaru.loc[terbaru[c_baca].idxmin(), c_plat]
            kalimat.append(f"**{_pendek(n)}** paling cepat membaca data")
        if kalimat:
            st.success(" dan ".join(kalimat) + ".")
    elif c_plat:
        st.info("Baru satu platform yang dites. Jalankan platform lain supaya bisa dibandingkan.")

    kolom = st.columns(len(terbaru))
    for kol, (_, b) in zip(kolom, terbaru.iterrows()):
        with kol:
            with st.container(border=True):
                st.markdown(f"**{_pendek(b[c_plat]) if c_plat else 'Hasil'}**")
                if c_tulis:
                    st.metric("Kecepatan simpan data", f"{_angka(b[c_tulis])} data/detik",
                              help="Makin tinggi makin bagus.")
                if c_baca:
                    st.metric("Waktu baca rata-rata", f"{_angka(b[c_baca], 2)} ms",
                              help="Makin rendah makin bagus. 1000 ms = 1 detik.")
                if c_agr:
                    st.metric("Waktu hitung ringkasan", f"{_angka(b[c_agr], 2)} ms",
                              help="Waktu menghitung rekap data (misalnya rata-rata suhu). Makin rendah makin bagus.")

    if c_plat:
        kiri, kanan = st.columns(2)
        if c_tulis:
            with kiri:
                st.markdown("**Kecepatan simpan data** (makin tinggi makin bagus)")
                _chart(terbaru, c_plat, c_tulis, "data/detik")
        if c_baca:
            with kanan:
                st.markdown("**Waktu baca rata-rata, dalam ms** (makin rendah makin bagus)")
                _chart(terbaru, c_plat, c_baca, "ms")

    with st.expander("Apa artinya istilah-istilah ini?"):
        st.markdown(
            "- **Kecepatan simpan data (throughput)**: berapa banyak data yang bisa disimpan database dalam 1 detik.\n"
            "- **Waktu baca (latency)**: berapa lama database menjawab satu permintaan baca. Satuannya milidetik (ms).\n"
            "- **Waktu hitung ringkasan (agregasi)**: berapa lama database menghitung rekap, misalnya rata-rata nilai sensor.\n"
            "- **p95**: waktu baca pada kondisi yang agak buruk. Artinya 95% permintaan selesai lebih cepat dari angka ini.\n"
            "- **Worker / concurrent**: berapa 'pengguna' yang mengakses database bersamaan."
        )

    # ===================== VERSI LENGKAP =====================
    with st.expander("Detail lengkap (data mentah)"):
        st.markdown("**Semua hasil run**")
        st.dataframe(df, width="stretch")
        st.download_button(
            "Unduh hasil (CSV)",
            df.to_csv(index=False).encode("utf-8"),
            "hasil_benchmark.csv",
            "text/csv",
        )

        if c_plat:
            for judul, c in [
                ("Throughput concurrent (record/detik)", c_conc),
                ("Latency baca p95 (ms)", c_p95),
                ("Latency agregasi rata-rata (ms)", c_agr),
            ]:
                if c:
                    st.markdown(f"**{judul}**")
                    _chart(terbaru, c_plat, c, judul)