'use client'
import { useEffect, useState, useTransition } from 'react'
import { useRouter } from 'next/navigation'
import { BrandedLoading } from '@/components/brand'

/**
 * Pindah halaman dari menu samping. router.push menahan halaman lama sampai halaman baru siap, jadi `tujuan` dipakai
 * kerangka untuk langsung menandai menu dan menampilkan pemuatan begitu diklik. `daftar` diunduh lebih dulu.
 */
export function usePindahMenu(daftar: string[]) {
  const router = useRouter()
  const [berjalan, mulai] = useTransition()
  const [target, setTarget] = useState<string | null>(null)
  const kunci = daftar.join(' ')
  useEffect(() => {
    for (const href of kunci.split(' ').filter(Boolean)) router.prefetch(href)
  }, [kunci, router])
  function pindah(href: string) {
    setTarget(href)
    mulai(() => router.push(href))
  }
  return { tujuan: berjalan ? target : null, pindah }
}

export function MemuatHalaman() {
  return <div className="page-loading"><BrandedLoading message="Memuat halaman..." /></div>
}
