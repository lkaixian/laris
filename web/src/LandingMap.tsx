import { useEffect, useRef, useState } from 'react'
import { Icon } from './icons'
import { t } from './i18n'
import type { Text } from './i18n'

// Johor and Singapore, drawn from Natural Earth 1:10m admin-1 outlines (public domain; simplified, equirectangular, 440 px per degree).
// Towns sit at their real coordinates. The arcs are an illustration of trade across the Straits, not real shipments.
const W = 924, H = 713
const JOHOR = 'M568 35L573 37L587 39L596 46L601 48L605 47L616 42L623 44L623 48L622 51L624 56L639 67L644 74L655 99L652 109L651 118L655 126L687 167L704 180L705 185L707 199L717 213L719 218L713 236L716 245L736 271L747 298L756 309L764 325L776 340L779 350L779 378L781 387L786 396L792 402L797 397L800 397L812 419L816 439L824 450L826 457L827 472L830 478L838 489L836 494L839 500L842 518L851 542L855 563L856 574L849 582L850 602L848 608L831 608L822 618L803 617L794 615L776 608L773 605L773 592L770 586L755 573L752 556L764 549L780 542L791 530L783 528L775 530L749 547L731 507L721 492L711 485L708 490L713 502L730 529L728 547L731 566L730 573L715 585L694 580L655 560L644 561L627 570L617 573L593 572L586 576L563 604L550 614L534 612L527 602L525 604L528 619L527 624L519 636L513 651L508 642L492 629L486 621L482 612L468 564L460 547L448 533L429 521L377 501L302 455L284 447L257 441L252 437L245 425L236 415L226 406L214 398L200 392L193 394L171 397L164 397L154 392L148 383L140 365L132 356L96 327L88 316L92 315L91 310L86 305L61 289L69 277L73 275L79 276L82 270L83 261L82 255L61 247L57 239L67 227L66 215L75 187L76 182L75 176L76 173L87 158L110 144L112 129L119 121L117 108L120 98L118 88L119 83L122 73L128 64L125 56L125 51L154 -26L156 -39L198 -23L204 -20L267 55L283 68L354 97L422 72L440 69L446 69L458 75L482 85L492 95L558 134L560 133L560 128L565 120L566 112L564 107L561 102L553 99L551 96L552 92L557 85L554 77L559 71L561 65L557 59L550 54L550 52L552 49L562 45ZM824 -16L825 6L824 11L819 15L811 18L802 19L795 16L783 2L782 -16L792 -23L797 -30L797 -36L794 -50L795 -55L797 -59L801 -62L806 -62L808 -60L810 -49L819 -34Z'
const NEAR = 'M-159 158L-159 156L-173 152L-186 144L-194 149L-208 150L-213 156L-216 145L-220 119L-230 113L-241 102L-249 77L-253 72L-259 69L-277 68L-276 57L-270 48L-268 35L-254 5L-260 -50L-249 -51L-218 -47L-207 -53L-203 -58L-197 -83L-184 -95L-180 -118L-170 -125L-173 -149L-171 -173L-178 -191L-178 -207L-185 -222L-191 -225L-185 -229L-183 -235L-181 -234L-168 -227L-162 -217L-150 -209L-132 -208L-129 -204L-126 -188L-124 -186L-117 -187L-97 -196L-75 -186L-20 -168L17 -162L37 -141L51 -123L140 -62L144 -62L148 -64L151 -60L156 -39L154 -26L125 51L128 64L122 73L119 83L118 88L120 98L117 108L119 118L112 129L110 144L47 130L15 115L-3 116L-36 126L-54 122L-75 113L-88 124L-107 129L-121 128L-122 134L-127 142L-130 142L-134 137L-145 150ZM61 289L-71 235L-86 226L-98 217L-131 180L-146 176L-154 171L-160 164L-159 158L-145 150L-134 137L-130 142L-127 142L-122 134L-121 128L-107 129L-88 124L-76 114L-54 122L-36 126L-3 116L15 115L47 130L110 144L87 158L75 176L76 184L67 210L67 227L57 239L61 247L82 255L82 270L79 276L73 275L69 277ZM481 -624L473 -620L464 -608L460 -601L459 -593L462 -580L479 -539L477 -528L467 -534L460 -521L455 -502L453 -463L445 -463L440 -457L435 -444L435 -435L456 -385L464 -374L479 -360L489 -345L483 -332L498 -335L477 -290L474 -272L482 -217L487 -200L477 -93L480 -76L494 -44L515 -17L568 35L562 45L552 49L550 54L557 59L561 65L559 71L554 77L557 85L551 96L563 105L565 110L566 117L559 129L560 133L554 132L492 95L482 85L458 75L446 69L422 72L356 97L352 97L283 68L267 55L204 -20L156 -39L151 -60L148 -64L144 -62L140 -62L51 -123L37 -141L17 -162L-20 -168L-75 -186L-97 -196L-117 -187L-124 -186L-126 -188L-129 -204L-132 -208L-154 -211L-162 -217L-168 -227L-177 -232L-183 -235L-185 -229L-191 -225L-205 -227L-229 -237L-257 -274L-248 -297L-251 -312L-257 -324L-257 -330L-248 -348L-240 -353L-236 -373L-247 -388L-254 -404L-272 -415L-281 -419L-290 -420L-300 -425L-306 -430L-322 -456L-329 -459L-331 -465L-329 -491L-336 -502L-339 -509L-341 -541L-342 -545L-347 -552L-337 -586L-352 -605L-358 -608L-364 -606L-370 -625L-369 -638L-383 -643L-389 -647L-387 -661L-394 -672L-395 -690L-396 -695L-403 -701L-398 -714L-398 -718L-401 -720L-426 -728L-431 -727L-438 -736L-444 -740L-435 -751L-429 -766L-424 -770L-426 -777L-431 -782L-434 -795L-434 -803L-427 -820L-404 -813L-391 -802L-383 -801L-379 -810L-365 -814L-356 -812L-341 -804L-333 -797L-327 -798L-319 -794L-304 -800L-297 -808L-280 -817L-274 -824L-256 -830L-253 -842L-252 -877L-247 -884L-241 -886L-236 -884L-233 -870L-222 -865L-221 -857L-219 -855L-202 -846L-200 -842L-201 -834L-199 -827L-196 -823L-191 -822L-188 -834L-178 -846L-174 -866L-174 -878L-170 -885L-167 -885L-164 -882L-160 -881L-153 -886L-147 -878L-141 -877L-135 -873L-131 -873L-103 -884L-98 -875L-97 -867L-80 -854L-77 -850L-75 -842L-70 -839L-64 -832L-54 -830L-45 -838L-32 -841L-19 -835L-5 -833L10 -851L10 -860L17 -865L26 -866L44 -863L49 -857L61 -849L71 -847L79 -851L89 -862L97 -857L109 -855L112 -857L113 -863L109 -876L115 -893L118 -894L128 -888L137 -888L150 -866L169 -853L191 -848L211 -850L217 -847L225 -840L230 -834L234 -820L231 -815L229 -802L220 -798L217 -791L220 -775L223 -769L236 -757L257 -756L263 -751L266 -752L269 -758L271 -760L275 -759L290 -745L293 -733L297 -732L297 -726L290 -710L292 -699L288 -697L280 -699L270 -693L266 -682L257 -670L251 -644L251 -626L243 -612L252 -599L259 -598L283 -608L290 -609L294 -606L315 -600L321 -595L338 -588L349 -576L364 -566L369 -565L375 -567L380 -557L391 -558L394 -547L408 -531L409 -519L414 -514L420 -500L427 -495L428 -497L427 -509L435 -518L437 -528L429 -553L430 -570L428 -574L421 -579L419 -585L421 -599L427 -606L429 -613L426 -635L438 -629L470 -628Z'
const SG = 'M659 650L655 653L649 654L639 653L633 652L627 643L618 639L607 637L598 636L579 636L571 634L568 628L570 621L583 603L585 594L587 590L592 585L598 581L602 580L611 582L621 580L620 598L625 605L633 611L633 613L629 617L630 619L634 620L641 627L641 636L642 641L646 645ZM681 636L677 637L659 650L646 645L642 641L641 636L641 627L648 620L648 616L646 613L649 609L657 604L654 597L652 594L653 590L656 587L671 586L674 582L686 588L684 591L682 600L675 603L672 606L670 610L671 619ZM711 598L726 603L728 605L722 614L715 623L706 630L696 633L685 634L681 636L671 619L670 610L672 606L675 603L682 600L681 605L685 608L695 612L697 614L701 614L702 606L706 604L709 601ZM686 588L696 594L711 598L709 601L706 604L702 606L701 614L697 614L695 612L685 608L681 605L682 595ZM621 580L634 575L640 573L652 573L663 577L674 582L671 586L656 587L653 590L652 594L654 597L657 604L649 609L646 613L648 616L648 620L641 627L634 620L630 619L629 617L633 613L633 611L625 605L620 598Z'

type Pt = [number, number]
const TOWNS: { n: string; p: Pt; to: Pt; d: number; l?: 'l' | 'b' | 'n' }[] = [  // Johor towns, the Singapore hub each arc runs to, d = start delay (s), l = label left / below / none
  { n: 'Muar', p: [96, 311], to: [633, 577], d: 0 },
  { n: 'Batu Pahat', p: [256, 394], to: [572, 629], d: 1.1 },
  { n: 'Kluang', p: [432, 319], to: [660, 645], d: 2.2 },
  { n: 'Kulai', p: [551, 480], to: [572, 629], d: .6, l: 'l' },
  { n: 'Senai', p: [581, 488], to: [722, 610], d: 1.7, l: 'n' },
  { n: 'Iskandar Puteri', p: [567, 583], to: [660, 645], d: 2.8, l: 'l' },
  { n: 'Pasir Gudang', p: [683, 563], to: [722, 610], d: 1.4 },
]
const HUBS: { n: string; p: Pt }[] = [{ n: 'Woodlands', p: [633, 577] }, { n: 'Tuas', p: [572, 629] }, { n: 'Changi', p: [722, 610] }, { n: 'Singapore CBD', p: [660, 645] }]
const LINKS: { n: Text; a: Pt; b: Pt }[] = [  // the two road crossings
  { n: { en: 'Causeway', ms: 'Tambak Johor', zh: '长堤' }, a: [612, 553], b: [633, 577] },
  { n: { en: 'Second Link', ms: 'Laluan Kedua', zh: '第二通道' }, a: [554, 612], b: [572, 629] },
]
// a curve that bows upward, so arcs fan out instead of overlapping
const arc = (a: Pt, b: Pt) => { const mx = (a[0] + b[0]) / 2, my = Math.min(a[1], b[1]) - 40 - Math.abs(a[0] - b[0]) * .18; return `M${a[0]} ${a[1]}Q${mx} ${my} ${b[0]} ${b[1]}` }

const S = {
  k: { en: 'One zone, two sides', ms: 'Satu zon, dua belah', zh: '一个特区，两岸相连' },
  h: { en: 'Made in Johor. Bought in Singapore.', ms: 'Dibuat di Johor. Dibeli di Singapura.', zh: '柔佛制造，新加坡采购。' },
  p: { en: 'The Johor–Singapore Special Economic Zone joins Johor workshops to buyers across the Straits. LARIS keeps the record in between, so a buyer on the other side can check you before the first order.',
    ms: 'Zon Ekonomi Khas Johor–Singapura menghubungkan bengkel di Johor dengan pembeli di seberang Selat. LARIS menyimpan rekod di antaranya, supaya pembeli di seberang boleh menyemak anda sebelum pesanan pertama.',
    zh: '柔新经济特区把柔佛的工坊与海峡对岸的买家连在一起。LARIS 记录两者之间的每一步，让对岸买家在首单前就能核实您。' },
  b: [
    { i: 'revenue', t: { en: 'Quote Singapore buyers in SGD, keep your books in MYR', ms: 'Sebut harga kepada pembeli Singapura dalam SGD, simpan akaun dalam MYR', zh: '用新币报价，账目仍以马币记录' } },
    { i: 'jobs', t: { en: 'Delivery orders signed on a phone at the gate', ms: 'Nota hantar ditandatangani pada telefon di pintu pagar', zh: '送货单在门口用手机签收' } },
    { i: 'check', t: { en: 'Readiness checks on your own records, by fixed rules', ms: 'Semakan kesediaan pada rekod anda sendiri, ikut peraturan tetap', zh: '依据固定规则检查您自己的记录' } },
  ] as const,
  label: { en: 'Map of Johor and Singapore. Lines run from Johor towns to Singapore across the Causeway and the Second Link.', ms: 'Peta Johor dan Singapura. Garisan dari bandar di Johor ke Singapura melalui Tambak Johor dan Laluan Kedua.', zh: '柔佛与新加坡地图。线条从柔佛各城镇经长堤和第二通道通往新加坡。' },
  johor: { en: 'Johor suppliers', ms: 'Pembekal Johor', zh: '柔佛供应商' }, sg: { en: 'Singapore buyers', ms: 'Pembeli Singapura', zh: '新加坡买家' },
  strait: { en: 'Straits of Johor', ms: 'Selat Tebrau', zh: '柔佛海峡' },
  src: { en: 'Outlines: Natural Earth. Routes are an illustration.', ms: 'Garis sempadan: Natural Earth. Laluan ialah ilustrasi.', zh: '轮廓：Natural Earth。路线仅为示意。' },
}

export function JohorMap() {
  const ref = useRef<HTMLDivElement>(null)
  const [on, setOn] = useState(false)
  const [still] = useState(() => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {  // start drawing the first time the map scrolls into view
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') { setOn(true); return }
    const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setOn(true); o.disconnect() } }, { threshold: .2 })
    o.observe(el); return () => o.disconnect()
  }, [])
  return (
    <div ref={ref} data-on={on || still} className="lp-map grid items-center gap-10 lg:grid-cols-[0.9fr_1.1fr]">
      <div>
        <p className="lp-kicker">{t(S.k)}</p>
        <h2 id="map-h" className="lp-sec-title mt-3 text-white">{t(S.h)}</h2>
        <p className="mt-4 text-[17px] leading-relaxed text-white/80">{t(S.p)}</p>
        <ul className="mt-7 grid gap-3">
          {S.b.map((x, n) => <li key={x.i} className="lp-map-li lp-dark-glass flex items-center gap-3 px-4 py-3 text-white" style={{ '--n': n } as React.CSSProperties}>
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-white text-[#0b1b26]"><Icon name={x.i} className="size-4" /></span><span className="font-medium">{t(x.t)}</span></li>)}
        </ul>
      </div>
      <figure className="lp-dark-glass relative m-0 overflow-hidden p-3 sm:p-5">
        <svg viewBox="60 250 840 450" role="img" aria-label={t(S.label)} className="block h-auto w-full">
          <defs>
            <pattern id="lpm-dots" width="14" height="14" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.1" fill="rgb(255 255 255 / .09)" /></pattern>
            <linearGradient id="lpm-jh" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#1fb6d9" stopOpacity=".55" /><stop offset="1" stopColor="#0a6aa8" stopOpacity=".35" /></linearGradient>
            <linearGradient id="lpm-arc" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#7fe3ff" /><stop offset="1" stopColor="#ffc44d" /></linearGradient>
            <radialGradient id="lpm-glow"><stop offset="0" stopColor="#ffc44d" stopOpacity=".55" /><stop offset="1" stopColor="#ffc44d" stopOpacity="0" /></radialGradient>
          </defs>
          <rect x="0" y="0" width={W} height={H} fill="url(#lpm-dots)" />
          <path d={NEAR} className="lpm-near" />
          <path d={JOHOR} pathLength={1} className="lpm-land lpm-johor" />
          <circle cx="660" cy="615" r="80" fill="url(#lpm-glow)" className="lpm-sg-glow" />
          <path d={SG} pathLength={1} className="lpm-land lpm-sg" />
          <text x="300" y="612" className="lpm-sea">{t(S.strait)}</text>
          {TOWNS.map((x, i) => <path key={x.n} id={`lpm-a${i}`} d={arc(x.p, x.to)} pathLength={1} className="lpm-arc" style={{ '--d': `${x.d}s` } as React.CSSProperties} />)}
          {!still && on && TOWNS.map((x, i) => (
            <circle key={x.n} r="4.5" className="lpm-parcel"><animateMotion dur="3.4s" begin={`${x.d + 1.6}s`} repeatCount="indefinite" keyPoints="0;1" keyTimes="0;1" calcMode="spline" keySplines=".45 .05 .35 1"><mpath href={`#lpm-a${i}`} /></animateMotion></circle>
          ))}
          {LINKS.map(l => <g key={l.n.en} className="lpm-link"><line x1={l.a[0]} y1={l.a[1]} x2={l.b[0]} y2={l.b[1]} /><text x={l.a[0] - 10} y={l.a[1] + (l.n.en === 'Causeway' ? -14 : 30)} textAnchor="end">{t(l.n)}</text></g>)}
          {TOWNS.map((x, i) => <g key={x.n} className="lpm-town" style={{ '--d': `${i * .12}s` } as React.CSSProperties}><circle cx={x.p[0]} cy={x.p[1]} r="11" className="lpm-ring" /><circle cx={x.p[0]} cy={x.p[1]} r="5" />{x.l !== 'n' && <text x={x.p[0] + (x.l === 'l' ? -12 : 12)} y={x.p[1] + 6} textAnchor={x.l === 'l' ? 'end' : 'start'}>{x.n}</text>}</g>)}
          {HUBS.map(x => <g key={x.n} className="lpm-hub"><circle cx={x.p[0]} cy={x.p[1]} r="5.5" /></g>)}
          <text x="890" y="688" textAnchor="end" className="lpm-sg-label">SINGAPORE</text>
          <text x="770" y="390" className="lpm-jh-label">JOHOR</text>
        </svg>
        <figcaption className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1 px-1 text-xs text-white/75">
          <span className="flex items-center gap-1.5"><i className="size-2.5 rounded-full bg-[#7fe3ff]" />{t(S.johor)}</span>
          <span className="flex items-center gap-1.5"><i className="size-2.5 rounded-full bg-[#ffc44d]" />{t(S.sg)}</span>
          <span className="ml-auto">{t(S.src)}</span>
        </figcaption>
      </figure>
    </div>
  )
}
