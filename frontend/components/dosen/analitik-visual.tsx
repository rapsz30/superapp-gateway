'use client'
import { useState } from 'react'
import { Button, Card, Empty, Tooltip, Typography } from 'antd'
import type { DashboardCard, DashboardRow } from '@/src/services/analitik-service'

/** Nama dashboard di Studio diawali "Superapp - "; awalan itu tidak berarti apa pun bagi pembaca. */
export const bersihJudul = (judul: string) => judul.replace(/^\s*superapp\s*-\s*/i, '')

const FORMAT = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 })
/** Angka dari AlurKerja bisa berupa teks ("19.0"); tampilkan dengan format Indonesia. */
export function angka(nilai: unknown): string {
  if (nilai === null || nilai === undefined || nilai === '') return '—'
  const n = Number(nilai)
  return typeof nilai !== 'boolean' && Number.isFinite(n) ? FORMAT.format(n) : String(nilai)
}

export type Bagian = { nama: string; nilai: number; warna: string }
export const WARNA_STATUS = { disetujui: '#0b8f7e', berjalan: '#d97706', lainnya: '#c3cddd' }

/** Satu batang yang terbagi per status; labelnya ditulis di legenda sehingga warna bukan satu-satunya penanda. */
function BatangBagian({ bagian, total, skala = total }: { bagian: Bagian[]; total: number; skala?: number }) {
  return (
    <div className="an-batang" role="img" aria-label={bagian.map((b) => `${b.nama} ${b.nilai}`).join(', ')}>
      <div className="an-batang-isi" style={{ width: `${skala > 0 ? (total / skala) * 100 : 0}%` }}>
        {bagian.filter((b) => b.nilai > 0).map((b) => (
          <Tooltip key={b.nama} title={`${b.nama}: ${angka(b.nilai)} dari ${angka(total)}`}>
            <span style={{ flexGrow: b.nilai, background: b.warna }} />
          </Tooltip>
        ))}
      </div>
    </div>
  )
}

function Legenda({ bagian }: { bagian: Bagian[] }) {
  return <ul className="an-legenda">{bagian.map((b) => <li key={b.nama}><i style={{ background: b.warna }} />{b.nama}<b>{angka(b.nilai)}</b></li>)}</ul>
}

export function KartuStatus({ judul, total, bagian }: { judul: string; total: number; bagian: Bagian[] }) {
  return (
    <Card size="small" className="an-status">
      <Typography.Text type="secondary">{judul}</Typography.Text>
      <div className="an-status-total"><strong>{angka(total)}</strong><span>diajukan</span></div>
      <BatangBagian bagian={bagian} total={total} />
      <Legenda bagian={bagian} />
    </Card>
  )
}

export function Petak({ label, nilai }: { label: string; nilai: unknown }) {
  return <Card size="small" className="an-petak"><Typography.Text type="secondary">{label}</Typography.Text><strong>{angka(nilai)}</strong></Card>
}

const BATAS = 8

/** Peringkat sebagai batang mendatar: nama panjang tetap terbaca, satu warna karena hanya satu ukuran. */
export function Peringkat({ baris, label, kode, ukuran }: { baris: DashboardRow[]; label: string; kode?: string; ukuran: string }) {
  const [semua, setSemua] = useState(false)
  const urut = [...baris].sort((a, b) => (Number(b[ukuran]) || 0) - (Number(a[ukuran]) || 0))
  const maks = Math.max(1, ...urut.map((b) => Number(b[ukuran]) || 0))
  return (
    <div>
      <ol className="an-peringkat">
        {(semua ? urut : urut.slice(0, BATAS)).map((b, i) => (
          <li key={i}>
            <div className="an-peringkat-nama"><span>{String(b[label] ?? '—')}{kode && <small>{String(b[kode] ?? '')}</small>}</span><b>{angka(b[ukuran])}</b></div>
            <div className="an-peringkat-jalur" title={`${ukuran}: ${angka(b[ukuran])}`}><i style={{ width: `${((Number(b[ukuran]) || 0) / maks) * 100}%` }} /></div>
          </li>
        ))}
      </ol>
      {urut.length > BATAS && <Button type="link" size="small" onClick={() => setSemua(!semua)}>{semua ? 'Tampilkan lebih sedikit' : `Tampilkan semua (${urut.length})`}</Button>}
    </div>
  )
}

/** Jumlah per kelompok (misalnya semester) yang dipecah menurut status, bukan batang total di samping bagiannya. */
export function PerKelompok({ baris, kelompok, total, bagianKolom }: { baris: DashboardRow[]; kelompok: string; total: string; bagianKolom: string[] }) {
  const data = baris.map((b) => {
    const jumlah = Number(b[total]) || 0
    const bagian: Bagian[] = bagianKolom.map((nama) => ({ nama, nilai: Number(b[nama]) || 0, warna: /setuju/i.test(nama) ? WARNA_STATUS.disetujui : WARNA_STATUS.berjalan }))
      .sort((x) => (x.warna === WARNA_STATUS.disetujui ? -1 : 1))
    const sisa = Math.max(0, jumlah - bagian.reduce((a, x) => a + x.nilai, 0))
    return { nama: `${kelompok} ${String(b[kelompok] ?? '—')}`, jumlah, bagian: [...bagian, { nama: 'Lainnya', nilai: sisa, warna: WARNA_STATUS.lainnya }] }
  })
  const maks = Math.max(1, ...data.map((d) => d.jumlah))
  const rekap = (data[0]?.bagian ?? []).map((b, i) => ({ ...b, nilai: data.reduce((a, d) => a + d.bagian[i].nilai, 0) }))
  return (
    <div>
      <div className="an-kelompok">
        {data.map((d) => (
          <div key={d.nama} className="an-kelompok-baris"><span>{d.nama}</span><BatangBagian bagian={d.bagian} total={d.jumlah} skala={maks} /><b>{angka(d.jumlah)}</b></div>
        ))}
      </div>
      <Legenda bagian={rekap} />
    </div>
  )
}

export type KataJudul = { kata: string; jumlah: number }

/** Kartu AlurKerja dengan kolom "Kata" dan "Jumlah" ditampilkan sebagai awan kata. */
export function kataDariKartu(kartu: DashboardCard): KataJudul[] | null {
  const kolom = Object.keys(kartu.baris[0] ?? {})
  const kata = kolom.find((n) => /^kata$/i.test(n))
  const jumlah = kolom.find((n) => /^jumlah$/i.test(n))
  if (!kata || !jumlah) return null
  return kartu.baris.map((b) => ({ kata: String(b[kata] ?? ''), jumlah: Number(b[jumlah]) || 0 }))
    .filter((k) => k.kata && k.jumlah > 0).sort((a, b) => b.jumlah - a.jumlah)
}

/** Kata yang sering muncul pada judul. Kata terbanyak di tengah; ukuran dan ketebalan mengikuti jumlah. */
export function AwanKata({ kata }: { kata: KataJudul[] }) {
  if (kata.length === 0) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Belum ada judul untuk dirangkum." />
  const maks = Math.max(...kata.map((k) => k.jumlah))
  const min = Math.min(...kata.map((k) => k.jumlah))
  // Selang-seling kiri dan kanan dari urutan terbanyak, sehingga yang besar berkumpul di tengah.
  const tata = kata.slice(0, 40).reduce<KataJudul[]>((hasil, k, i) => (i % 2 ? [...hasil, k] : [k, ...hasil]), [])
  return (
    <div className="an-awan-kisi">
      <ul className="an-awan" aria-label="Kata yang sering muncul pada judul">
        {tata.map((k) => {
          const bobot = maks === min ? 0.4 : (k.jumlah - min) / (maks - min)
          const tingkat = bobot > 0.66 ? 3 : bobot > 0.2 ? 2 : 1
          return (
            <li key={k.kata} className={`an-kata-${tingkat}`} style={{ fontSize: Math.round(14 + bobot * 30) }}>
              <Tooltip title={`Muncul di ${k.jumlah} judul`}><span tabIndex={0}>{k.kata}</span></Tooltip>
            </li>
          )
        })}
      </ul>
      <div className="an-awan-daftar">
        <Typography.Text strong>Paling sering</Typography.Text>
        <ol>{kata.slice(0, 5).map((k) => <li key={k.kata}><span>{k.kata}</span><b>{k.jumlah} judul</b></li>)}</ol>
      </div>
    </div>
  )
}

/** Kartu angka yang bisa digabung menjadi satu ringkasan status per jenis pengajuan. */
export function pisahkanStatus(kartu: DashboardCard[]) {
  const angkaKartu = kartu.filter((k) => k.jenis === 'number' && !k.galat && k.baris.length === 1)
  const nilaiDari = (k: DashboardCard) => {
    const nama = k.konfigurasi.value_column && k.konfigurasi.value_column in k.baris[0] ? k.konfigurasi.value_column : Object.keys(k.baris[0])[0]
    return { nama, nilai: k.baris[0][nama] }
  }
  const dipakai = new Set<string>()
  const status = [['rencana', 'Rencana studi'], ['judul', 'Judul tugas akhir']].flatMap(([kunci, judul]) => {
    const cari = (akhiran: string) => angkaKartu.find((k) => nilaiDari(k).nama.toLowerCase() === `${kunci} ${akhiran}`)
    const diajukan = cari('diajukan')
    const disetujui = cari('disetujui')
    const menunggu = cari('menunggu')
    if (!diajukan || !disetujui) return []
    for (const k of [diajukan, disetujui, menunggu]) if (k) dipakai.add(k.id)
    const total = Number(nilaiDari(diajukan).nilai) || 0
    const s = Number(nilaiDari(disetujui).nilai) || 0
    const m = menunggu ? Number(nilaiDari(menunggu).nilai) || 0 : 0
    const bagian: Bagian[] = [
      { nama: 'Disetujui', nilai: s, warna: WARNA_STATUS.disetujui },
      ...(menunggu ? [{ nama: 'Menunggu keputusan', nilai: m, warna: WARNA_STATUS.berjalan }] : []),
      { nama: menunggu ? 'Lainnya' : 'Belum disetujui', nilai: Math.max(0, total - s - m), warna: WARNA_STATUS.lainnya },
    ]
    return [{ kunci, judul, total, bagian }]
  })
  const petak = angkaKartu.filter((k) => !dipakai.has(k.id)).map((k) => ({ id: k.id, label: k.konfigurasi.header || bersihJudul(k.judul), nilai: nilaiDari(k).nilai, kolom: nilaiDari(k).nama }))
  // Tabel satu baris sebenarnya kumpulan angka; kolom yang sudah tampil di atas tidak diulang.
  const sudah = new Set(angkaKartu.map((k) => nilaiDari(k).nama.toLowerCase()))
  for (const k of kartu) {
    if (k.jenis !== 'table' || k.galat || k.baris.length !== 1) continue
    const baris = k.baris[0]
    if (!Object.values(baris).every((v) => v === null || Number.isFinite(Number(v)))) continue
    dipakai.add(k.id)
    for (const [kolom, nilai] of Object.entries(baris)) if (!sudah.has(kolom.toLowerCase())) petak.push({ id: `${k.id}-${kolom}`, label: `${kolom} (disetujui)`.replace(/\(menit\) \(disetujui\)/, '(menit, disetujui)'), nilai, kolom })
  }
  const angkaIds = new Set(angkaKartu.map((k) => k.id))
  return { status, petak, lainnya: kartu.filter((k) => !dipakai.has(k.id) && !angkaIds.has(k.id)) }
}
