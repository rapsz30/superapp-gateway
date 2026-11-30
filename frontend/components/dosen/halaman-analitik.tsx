'use client'
import { ReloadOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Empty, Flex, Select, Table, Tabs, Typography } from 'antd'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BrandedLoading } from '@/components/brand'
import { waktu, useMuat } from './bersama'
import { analitikService, type DashboardCard, type TabAnalitik } from '@/src/services/analitik-service'
import { angka, AwanKata, bersihJudul, kataDariKartu, KartuStatus, PerKelompok, Peringkat, Petak, pisahkanStatus } from './analitik-visual'

const WARNA = ['#2563eb', '#059669', '#d97706', '#7c3aed', '#e11d48', '#0891b2', '#ea580c', '#65a30d']

const TAB: { key: TabAnalitik; label: string }[] = [
  { key: 'ringkasan', label: 'Ringkasan' },
  { key: 'matkul', label: 'Mata Kuliah' },
  { key: 'judul', label: 'Judul Tugas Akhir' },
]

export function HalamanAnalitik() {
  const [tab, setTab] = useState<TabAnalitik>('ringkasan')
  // Kosong = pilihan bawaan server (prodi sendiri untuk kaprodi, semua prodi untuk superadmin).
  const [prodiId, setProdiId] = useState('')
  return (
    <>
      <Tabs activeKey={tab} onChange={(kunci) => setTab(kunci as TabAnalitik)} items={TAB} />
      <IsiDashboard key={tab} tab={tab} prodiId={prodiId} onProdi={setProdiId} />
    </>
  )
}

/**
 * Cerminan dashboard Analytics AlurKerja: judul, susunan, dan angka diambil saat halaman dimuat, jadi perubahan di
 * Studio ikut tampil. Jenis visual yang belum dikenal ditampilkan sebagai tabel.
 */
function IsiDashboard({ tab, prodiId, onProdi }: { tab: TabAnalitik; prodiId: string; onProdi: (id: string) => void }) {
  const { data, galat, memuat, muat } = useMuat(`analitik-${tab}-${prodiId}`, () => analitikService.dashboard(tab, prodiId), 60_000)

  if (!data) return galat ? <Alert type="error" showIcon title={galat} action={<Button size="small" onClick={() => void muat()}>Coba lagi</Button>} /> : <div className="analitik-muat"><BrandedLoading message="Memuat analitik..." /></div>

  const { status, petak, lainnya } = pisahkanStatus(data.kartu)

  return (
    <Flex vertical gap={16}>
      <Flex justify="space-between" align="flex-start" gap={12} wrap>
        <Typography.Text type="secondary">
          {data.prodi ? `Program studi ${data.prodi.nama}` : 'Seluruh program studi'} · tanpa nama mahasiswa · sumber AlurKerja, diambil {waktu(data.diambil_pada)}
        </Typography.Text>
        <Flex gap={8} wrap>
          {(data.pilihan_prodi?.length > 1 || (data.boleh_semua && data.pilihan_prodi?.length > 0)) && (
            <Select aria-label="Program studi" style={{ minWidth: 220 }} value={data.prodi?.id ?? ''} onChange={onProdi}
              options={[...(data.boleh_semua ? [{ value: '', label: 'Semua program studi' }] : []), ...data.pilihan_prodi.map((p) => ({ value: p.id, label: p.nama }))]} />
          )}
          <Button icon={<ReloadOutlined />} loading={memuat} onClick={() => void muat()}>Muat ulang</Button>
        </Flex>
      </Flex>
      {galat && <Alert type="warning" showIcon title={`Data terakhir masih ditampilkan. ${galat}`} />}
      {data.kartu.length === 0 && <Empty description="Dashboard ini belum memiliki kartu." />}
      {status.length > 0 && (
        // Satu ringkasan dengan satu angka tambahan dibuat sebaris, supaya angka itu tidak melebar sendirian.
        <div className={status.length === 1 && petak.length === 1 ? 'an-sebaris' : 'an-status-kisi'}>
          {status.map((x) => <KartuStatus key={x.kunci} judul={x.judul} total={x.total} bagian={x.bagian} />)}
          {status.length === 1 && petak.length === 1 && <Petak label={petak[0].label} nilai={petak[0].nilai} />}
        </div>
      )}
      {petak.length > 0 && !(status.length === 1 && petak.length === 1) && <div className="an-petak-kisi">{petak.map((x) => <Petak key={x.id} label={x.label} nilai={x.nilai} />)}</div>}
      {lainnya.length > 0 && (
        <div className="analitik-kisi">
          {/* Awan kata didahulukan dan selalu selebar halaman. */}
          {[...lainnya].sort((a, b) => Number(!!kataDariKartu(b)) - Number(!!kataDariKartu(a))).map((kartu) => (
            <Card key={kartu.id} size="small" title={bersihJudul(kartu.judul) || 'Kartu'} style={{ gridColumn: `span ${!kataDariKartu(kartu) && lainnya.some((lain) => lain.id !== kartu.id && lain.y === kartu.y) ? kartu.w : 12}` }}>
              <Isi kartu={kartu} />
            </Card>
          ))}
        </div>
      )}
    </Flex>
  )
}

function Isi({ kartu }: { kartu: DashboardCard }) {
  const { konfigurasi: k, baris, jenis } = kartu
  if (kartu.galat) return <Alert type="warning" showIcon title={kartu.galat} />
  if (baris.length === 0) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Belum ada data." />
  const kolom = Object.keys(baris[0])
  const kata = kataDariKartu(kartu)
  if (kata) return <AwanKata kata={kata} />

  const sumbuX = k.x_axis && kolom.includes(k.x_axis) ? k.x_axis : kolom[0]
  const seri = (k.y_axis ?? []).filter((nama) => kolom.includes(nama))
  if (jenis === 'bar' && seri.length === 1) {
    // Bila hasilnya memuat nama mata kuliah, nama itu yang dibaca; sumbu aslinya (kode) menjadi keterangan.
    const nama = kolom.find((n) => /^(nama|mata kuliah)$/i.test(n))
    return <Peringkat baris={baris} label={nama ?? sumbuX} kode={nama && nama !== sumbuX ? sumbuX : undefined} ukuran={seri[0]} />
  }
  const total = seri.find((n) => /^diajukan$/i.test(n))
  if (jenis === 'bar' && total && seri.length > 1) {
    return <PerKelompok baris={baris} kelompok={sumbuX} total={total} bagianKolom={seri.filter((n) => n !== total)} />
  }
  if ((jenis === 'bar' || jenis === 'line') && seri.length > 0) {
    const warna = k.colors?.length ? k.colors : WARNA
    const data = baris.map((b) => ({ ...Object.fromEntries(seri.map((nama) => [nama, Number(b[nama]) || 0])), [sumbuX]: String(b[sumbuX] ?? '') }))
    const sumbu = <><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey={sumbuX} tick={{ fontSize: 12 }} /><YAxis allowDecimals={false} width={34} tick={{ fontSize: 12 }} /><Tooltip />{k.legend !== false && <Legend />}</>
    return (
      <ResponsiveContainer width="100%" height={260}>
        {jenis === 'line'
          ? <LineChart data={data}>{sumbu}{seri.map((nama, i) => <Line key={nama} isAnimationActive={false} dataKey={nama} stroke={warna[i % warna.length]} />)}</LineChart>
          : <BarChart data={data}>{sumbu}{seri.map((nama, i) => <Bar key={nama} isAnimationActive={false} dataKey={nama} fill={warna[i % warna.length]} radius={[4, 4, 0, 0]} />)}</BarChart>}
      </ResponsiveContainer>
    )
  }

  return <Table size="small" scroll={{ x: true }} pagination={baris.length > 10 ? { pageSize: 10 } : false}
    rowKey="_kunci" dataSource={baris.map((b, i) => ({ ...b, _kunci: i }))}
    columns={kolom.map((nama) => ({ title: nama, dataIndex: nama, render: (v: unknown) => angka(v) }))} />
}
