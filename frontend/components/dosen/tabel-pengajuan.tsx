'use client'
import Link from 'next/link'
import { Table, Typography, type TableColumnsType } from 'antd'
import type { Submission } from '@/src/services/pengajuan-service'
import { TagKeadaan, kaliRevisi, lama, waktu } from './bersama'

export function TabelPengajuan({ data, memuat, kosong, tampilDpa, final }: {
  data: Submission[]
  memuat: boolean
  kosong: string
  tampilDpa?: boolean
  /** Daftar riwayat: tampilkan waktu keputusan, bukan lama menunggu. */
  final?: boolean
}) {
  const kolom: TableColumnsType<Submission> = [
    {
      title: 'Mahasiswa',
      key: 'mahasiswa',
      render: (_, p) => (
        <Link href={`/dosen/pengajuan/${p.id}`}><Typography.Text strong>{p.mahasiswa?.nama_lengkap ?? '—'}</Typography.Text></Link>
      ),
    },
    { title: 'NIM', key: 'nim', render: (_, p) => p.mahasiswa?.nim ?? '—' },
    { title: 'Untuk semester', dataIndex: 'semester_target', align: 'center' },
    { title: 'Mata kuliah', key: 'jumlah_mk', align: 'right', render: (_, p) => p.jumlah_mk ?? '—' },
    { title: 'SKS', key: 'total_sks', align: 'right', render: (_, p) => p.total_sks ?? '—' },
    ...(tampilDpa ? [{ title: 'Pembimbing akademik', key: 'dpa', render: (_: unknown, p: Submission) => p.dpa?.nama_lengkap ?? '—' }] : []),
    { title: 'Status', key: 'status', render: (_, p) => <TagKeadaan p={p} /> },
    { title: 'Direvisi', dataIndex: 'jumlah_revisi', render: (v: number) => kaliRevisi(v) },
    { title: 'Diajukan', key: 'diajukan', render: (_, p) => waktu(p.diajukan_pada) },
    final
      ? { title: 'Diputuskan', key: 'putus', render: (_, p) => waktu(p.diputuskan_pada) }
      : { title: 'Sejak diajukan', key: 'lama', render: (_, p) => (p.status === 'diajukan' ? lama(p.diajukan_pada) : '—') },
    { title: 'Aksi', key: 'aksi', fixed: 'right', width: 80, render: (_, p) => <Link href={`/dosen/pengajuan/${p.id}`}>{p.status === 'diajukan' && p.tahap === 'tinjau' && !tampilDpa ? 'Tinjau' : 'Lihat'}</Link> },
  ]
  return <Table rowKey="id" columns={kolom} dataSource={data} loading={memuat} scroll={{ x: 'max-content' }} locale={{ emptyText: kosong }} pagination={{ pageSize: 20, hideOnSinglePage: true }} />
}
