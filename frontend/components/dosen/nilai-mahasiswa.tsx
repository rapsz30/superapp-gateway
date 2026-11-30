'use client'
import { Alert, Button, Card, Collapse, Empty, Flex, Table, Tag, Typography } from 'antd'
import { dosenService } from '@/src/services/dosen-service'
import type { CourseGrade } from '@/src/services/pengajuan-service'
import { useMuat } from './bersama'

const angka = (n: number | null) => (n === null ? '—' : n.toLocaleString('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 }))
const namaSemester = (semester: number) => (semester ? `Semester ${semester}` : 'Semua mata kuliah (semester tidak tercantum di KHS)')

function Nilai({ mk }: { mk: CourseGrade }) {
  if (mk.status === 'tidak_lulus') return <Tag color="error">{mk.nilai} · tidak lulus</Tag>
  if (mk.status === 'bersyarat') return <Tag color="warning">{mk.nilai} · bersyarat</Tag>
  return <Tag>{mk.nilai}</Tag>
}

/** Nilai yang sudah ditempuh, per semester, supaya rekomendasi bisa dinilai terhadap riwayat mahasiswa. */
export function NilaiMahasiswa({ id, kodeRencana }: { id: string; kodeRencana: string[] }) {
  // Nilai berasal dari satu KHS yang sudah dibaca, jadi cukup disegarkan jarang.
  const { data, galat, memuat, muat } = useMuat(`nilai-${id}`, () => dosenService.nilai(id), 120_000)
  const r = data?.ringkasan
  const rencana = new Set(kodeRencana.map((k) => k.toUpperCase()))
  const semester = r?.per_semester ?? []
  const terbaca = semester.filter((s) => s.semester > 0)

  return (
    <Card className="dosen-detail-card" title="Nilai mata kuliah yang sudah diperoleh" loading={memuat && !data}
      extra={r && <Typography.Text type="secondary">{r.jumlah_mk} mata kuliah · {r.sks_total} SKS ditempuh</Typography.Text>}>
      {!data ? <Alert type="warning" showIcon title={galat || 'Nilai belum dapat dimuat.'} action={<Button size="small" onClick={() => void muat()}>Coba lagi</Button>} />
        : !r || semester.length === 0 ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Nilai belum tersedia untuk pengajuan ini." />
        : (
          <Flex vertical gap={14}>
            {terbaca.length === 0 && <Alert type="info" showIcon title="KHS ini tidak mencantumkan semester tiap mata kuliah, sehingga nilainya tidak bisa dipisahkan per semester." />}
            {terbaca.length > 1 && (
              <ul className="dosen-ip" aria-label="Indeks prestasi per semester">
                {terbaca.map((s) => <li key={s.semester}><span>Semester {s.semester}</span><strong>{angka(s.ip)}</strong><small>{s.sks} SKS</small></li>)}
              </ul>
            )}
            <Collapse
              // Terbuka: semester terakhir, serta semester yang memuat mata kuliah yang masuk rencana (diulang).
              defaultActiveKey={[...new Set([terbaca.at(-1) ?? semester[0], ...semester.filter((s) => s.mk.some((mk) => rencana.has(mk.kode.toUpperCase())))].map((s) => String(s.semester)))]}
              items={semester.map((s) => ({
                key: String(s.semester),
                label: <Typography.Text strong>{namaSemester(s.semester)}</Typography.Text>,
                extra: <Typography.Text type="secondary">IP {angka(s.ip)} · {s.sks} SKS · {s.mk.length} mata kuliah</Typography.Text>,
                children: (
                  <Table
                    size="small"
                    rowKey="_kunci"
                    dataSource={s.mk.map((mk, i) => ({ ...mk, _kunci: `${mk.kode}-${i}` }))}
                    pagination={false}
                    scroll={{ x: 'max-content' }}
                    columns={[
                      { title: 'Kode', dataIndex: 'kode' },
                      { title: 'Mata kuliah', dataIndex: 'nama', render: (nama: string, mk) => <>{nama} {rencana.has(mk.kode.toUpperCase()) && <Tag color="blue">Masuk rencana</Tag>}</> },
                      { title: 'SKS', dataIndex: 'sks', render: (v: number | null) => v ?? '—' },
                      { title: 'Nilai', key: 'nilai', render: (_, mk) => <Nilai mk={mk} /> },
                    ]}
                  />
                ),
              }))}
            />
            <Typography.Text type="secondary">Sumber: KHS yang diunggah untuk pengajuan ini.</Typography.Text>
          </Flex>
        )}
    </Card>
  )
}
