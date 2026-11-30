/** Pecah penjelasan menjadi butir: per kalimat, titik koma, atau tanda pisah panjang. */
export function pecahButir(teks: string): string[] {
  return String(teks ?? '')
    // Titik hanya memisahkan bila diikuti spasi dan huruf besar, sehingga "3,5" atau "mis. ini" tetap utuh.
    .split(/(?<=[.!?])\s+(?=[A-Z])|\s*;\s*|\s+—\s+/)
    .map((bagian) => bagian.trim())
    .filter(Boolean)
    .map((bagian) => bagian[0].toUpperCase() + bagian.slice(1))
}

export function Butir({ teks }: { teks: string }) {
  const butir = pecahButir(teks)
  if (butir.length === 0) return <>—</>
  return <ul className="dosen-butir">{butir.map((b, i) => <li key={i}>{b}</li>)}</ul>
}
