'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { Alert, App, Button, Card, Descriptions, Flex, Input, Table, Tag, Tooltip, Typography } from 'antd'
import { ArrowLeftOutlined, CheckOutlined, RollbackOutlined } from '@ant-design/icons'
import { BrandedLoading } from '@/components/brand'
import { errorMessage } from '@/src/lib/api'
import { dosenService } from '@/src/services/dosen-service'
import { TagKeadaan, kaliRevisi, useMuat, waktu } from './bersama'
import { Butir } from './butir'
import { useDosen } from './dosen-shell'
import { NilaiMahasiswa } from './nilai-mahasiswa'

export function DetailPengajuan({ id }: { id: string }) {
  const dosen = useDosen()
  const router = useRouter()
  const { message, modal } = App.useApp()
  const { data: p, galat, memuat, muat } = useMuat(id, () => dosenService.ambil(id), 8_000)
  const [catatan, setCatatan] = useState('')
  const [wajibCatatan, setWajibCatatan] = useState(false)
  const [mengirim, setMengirim] = useState<'setuju' | 'revisi' | null>(null)

  if (!p) {
    return memuat ? <div className="page-loading"><BrandedLoading message="Memuat detail rencana studi..." /></div> : <Alert type="error" showIcon title={galat || 'Pengajuan tidak ditemukan.'} action={<Button onClick={() => router.back()}>Kembali</Button>} />
  }

  const sayaDpa = p.dpa?.id === dosen.id
  const menunggu = p.status === 'diajukan' && p.tahap === 'tinjau'
  const bacaan = p.hasil_bacaan ?? {}
  const rencana = p.rencana ?? null

  async function kirim(keputusan: 'setuju' | 'revisi') {
    setMengirim(keputusan)
    try {
      await dosenService.putuskan(id, keputusan, catatan)
      message.success(keputusan === 'setuju' ? 'Rencana studi disetujui.' : 'Permintaan revisi dikirim.')
      setCatatan('')
    } catch (error) {
      message.error(errorMessage(error))
    } finally {
      await muat()
      setMengirim(null)
    }
  }

  function setujui() {
    modal.confirm({
      title: 'Setujui rencana studi ini?',
      content: `${p?.mahasiswa?.nama_lengkap ?? 'Mahasiswa'}, semester ${p?.semester_target}, ${rencana?.total_sks ?? 0} SKS. Keputusan tidak dapat diubah.`,
      okText: 'Setujui',
      cancelText: 'Batal',
      onOk: () => kirim('setuju'),
    })
  }

  function mintaRevisi() {
    if (!catatan.trim()) {
      setWajibCatatan(true)
      return
    }
    void kirim('revisi')
  }

  return (
    <Flex vertical gap={18} className="dosen-detail-page">
      <div className="dosen-detail-back"><Button icon={<ArrowLeftOutlined />} onClick={() => router.push('/dosen/tinjau')}>Kembali ke antrean</Button></div>
      {galat && <Alert type="error" showIcon title={galat} />}
      {p.pesan_galat && <Alert type="error" showIcon title="Proses bermasalah" description={p.pesan_galat} />}

      <Card className="dosen-detail-identity" title={<div className="dosen-detail-title"><Typography.Text className="dosen-detail-eyebrow">RENCANA STUDI</Typography.Text><Typography.Title level={4}>{p.mahasiswa?.nama_lengkap ?? 'Mahasiswa'}</Typography.Title><Flex align="center" gap={8} wrap><Tag color="blue" className="dosen-semester">Rencana untuk semester {p.semester_target}</Tag><Typography.Text type="secondary">{p.prodi?.nama ?? 'Program studi'}</Typography.Text></Flex></div>} extra={<TagKeadaan p={p} />}>
        <Descriptions column={{ xs: 1, md: 2 }} items={[
          { key: 'nim', label: 'NIM', children: p.mahasiswa?.nim ?? '—' },
          { key: 'prodi', label: 'Program studi', children: p.prodi?.nama ?? '—' },
          { key: 'semester', label: 'Semester tujuan', children: `Semester ${p.semester_target}` },
          { key: 'dpa', label: 'Pembimbing akademik', children: p.dpa?.nama_lengkap ?? '—' },
          { key: 'panduan', label: 'Pedoman akademik acuan', children: `Versi ${p.panduan.versi}${p.panduan.versi_aktif_sekarang && p.panduan.versi_aktif_sekarang !== p.panduan.versi ? ` (terbaru: versi ${p.panduan.versi_aktif_sekarang})` : ''}` },
          { key: 'diajukan', label: 'Diajukan', children: waktu(p.diajukan_pada) },
          { key: 'revisi', label: 'Direvisi', children: kaliRevisi(p.jumlah_revisi) },
          { key: 'putus', label: 'Diputuskan', children: waktu(p.diputuskan_pada) },
        ]} />
        {p.catatan_dpa && <Alert type="info" showIcon title="Catatan pembimbing akademik" description={p.catatan_dpa} />}
      </Card>

      <Card className="dosen-detail-card" title="Ringkasan akademik dari KHS">
        <Descriptions column={{ xs: 1, md: 3 }} items={[
          { key: 'ipk', label: 'IPK', children: typeof bacaan.ipk === 'number' ? bacaan.ipk.toLocaleString('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '—' },
          { key: 'sks', label: 'SKS yang sudah lulus', children: bacaan.sks_lulus ?? '—' },
          { key: 'yakin', label: 'Ketepatan pembacaan KHS', children: typeof bacaan.keyakinan === 'number' ? <Tooltip title="Perkiraan sistem. Bila di bawah 90%, cocokkan nilainya dengan berkas KHS mahasiswa."><span tabIndex={0}>{Math.round(bacaan.keyakinan * 100)}%</span></Tooltip> : '—' },
          { key: 'ulang', label: 'Mata kuliah yang perlu diulang', children: bacaan.mk_ulang?.length ? bacaan.mk_ulang.join(', ') : 'Tidak ada' },
        ]} />
      </Card>

      {(sayaDpa || dosen.roles.includes('superadmin')) && <NilaiMahasiswa id={id} kodeRencana={rencana?.rencana_mk?.map((mk) => mk.kode) ?? []} />}

      <Card className="dosen-detail-card" title={`Rekomendasi rencana studi semester ${p.semester_target}`}>
        {!rencana?.rencana_mk?.length ? <Typography.Text type="secondary">Rencana belum tersedia.</Typography.Text> : (
          <Flex vertical gap={12}>
            {rencana.peringatan?.map((teks) => <Alert key={teks} type="warning" showIcon title={teks} />)}
            <Table
              rowKey="kode"
              dataSource={rencana.rencana_mk}
              pagination={false}
              scroll={{ x: 720 }}
              tableLayout="fixed"
              columns={[
                { title: 'Kode', dataIndex: 'kode', width: 100 },
                { title: 'Mata kuliah', dataIndex: 'nama', width: '26%' },
                { title: 'SKS', dataIndex: 'sks', width: 70, render: (v: number | null) => v ?? '—' },
                { title: 'Alasan', dataIndex: 'alasan', render: (v: string) => <Butir teks={v} /> },
              ]}
            />
            <Typography.Text strong>Total: {rencana.total_sks ?? '—'} SKS</Typography.Text>
            {rencana.alasan && <div><Typography.Text strong>Catatan sistem</Typography.Text><Butir teks={rencana.alasan} /></div>}
          </Flex>
        )}
      </Card>

      {sayaDpa && menunggu && (
        <Card className="dosen-decision-card" title="Keputusan Anda">
          <Flex vertical gap={12}>
            <div>
              <Input.TextArea aria-label="Catatan untuk mahasiswa" rows={3} maxLength={2000} showCount value={catatan} status={wajibCatatan ? 'error' : undefined}
                onChange={(e) => { setCatatan(e.target.value); setWajibCatatan(false) }}
                placeholder="Catatan (wajib bila meminta revisi), misalnya: maksimal 18 SKS, dahulukan mata kuliah yang diulang." />
              {wajibCatatan && <Typography.Text type="danger">Isi catatan supaya rencana dapat direvisi.</Typography.Text>}
            </div>
            <Flex gap={8} wrap style={{ marginTop: 8 }}>
              <Button type="primary" icon={<CheckOutlined />} loading={mengirim === 'setuju'} disabled={mengirim !== null} onClick={setujui}>Setujui</Button>
              <Button icon={<RollbackOutlined />} loading={mengirim === 'revisi'} disabled={mengirim !== null} onClick={mintaRevisi}>Minta revisi</Button>
            </Flex>
          </Flex>
        </Card>
      )}
    </Flex>
  )
}
