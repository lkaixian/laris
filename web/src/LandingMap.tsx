import { useEffect, useRef, useState } from 'react'
import { scene, type Cam, type MapData } from './landingMap3d'
import { Icon } from './icons'
import { t } from './i18n'
import type { Text } from './i18n'

// Johor and Singapore, drawn from Natural Earth 1:10m admin-1 outlines (public domain; simplified, equirectangular, 440 px per degree).
// Towns sit at their real coordinates. The arcs are an illustration of trade across the Straits, not real shipments.
// Drawn as a small 3D scene (src/landingMap3d.ts): the land is raised, the camera drifts and follows the pointer, routes rise over the Strait.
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
  { n: { en: 'Causeway', ms: 'Tambak Johor', zh: '长堤', ta: 'காஸ்வே' }, a: [612, 553], b: [633, 577] },
  { n: { en: 'Second Link', ms: 'Laluan Kedua', zh: '第二通道', ta: 'இரண்டாம் இணைப்புப் பாலம்' }, a: [554, 612], b: [572, 629] },
]

const S = {
  k: { en: 'One zone, two sides', ms: 'Satu zon, dua belah', zh: '一个特区，两岸相连', ta: 'ஒரு மண்டலம், இரு பக்கங்கள்' },
  h: { en: 'Made in Johor. Bought in Singapore.', ms: 'Dibuat di Johor. Dibeli di Singapura.', zh: '柔佛制造，新加坡采购。', ta: 'ஜோகூரில் தயாரிப்பு. சிங்கப்பூரில் விற்பனை.' },
  p: { en: 'The Johor–Singapore Special Economic Zone joins Johor workshops to buyers across the Straits. LARIS keeps the record in between, so a buyer on the other side can check you before the first order.',
    ms: 'Zon Ekonomi Khas Johor–Singapura menghubungkan bengkel di Johor dengan pembeli di seberang Selat. LARIS menyimpan rekod di antaranya, supaya pembeli di seberang boleh menyemak anda sebelum pesanan pertama.',
    zh: '柔新经济特区把柔佛的工坊与海峡对岸的买家连在一起。LARIS 记录两者之间的每一步，让对岸买家在首单前就能核实您。', ta: 'ஜோகூர்–சிங்கப்பூர் சிறப்புப் பொருளாதார மண்டலம் ஜோகூர் பட்டறைகளை நீரிணைக்கு அப்பால் உள்ள வாங்குபவர்களுடன் இணைக்கிறது. இடையில் உள்ள பதிவை LARIS வைத்திருக்கிறது, எனவே மறுபக்க வாங்குபவர் முதல் ஆர்டருக்கு முன்பே உங்களைச் சரிபார்க்கலாம்.' },
  b: [
    { i: 'revenue', t: { en: 'Quote Singapore buyers in SGD, keep your books in MYR', ms: 'Sebut harga kepada pembeli Singapura dalam SGD, simpan akaun dalam MYR', zh: '用新币报价，账目仍以马币记录', ta: 'சிங்கப்பூர் வாங்குபவர்களுக்கு SGD யில் மேற்கோள், உங்கள் கணக்கு MYR இல்' } },
    { i: 'jobs', t: { en: 'Delivery orders signed on a phone at the gate', ms: 'Nota hantar ditandatangani pada telefon di pintu pagar', zh: '送货单在门口用手机签收', ta: 'வாயிலிலேயே தொலைபேசியில் கையொப்பமிடப்படும் டெலிவரி ஆர்டர்கள்' } },
    { i: 'check', t: { en: 'Readiness checks on your own records, by fixed rules', ms: 'Semakan kesediaan pada rekod anda sendiri, ikut peraturan tetap', zh: '依据固定规则检查您自己的记录', ta: 'உங்கள் சொந்தப் பதிவுகளில், நிலையான விதிகளின்படி தயார்நிலைச் சோதனைகள்' } },
  ] as const,
  label: { en: 'Map of Johor and Singapore. Lines run from Johor towns to Singapore across the Causeway and the Second Link.', ms: 'Peta Johor dan Singapura. Garisan dari bandar di Johor ke Singapura melalui Tambak Johor dan Laluan Kedua.', zh: '柔佛与新加坡地图。线条从柔佛各城镇经长堤和第二通道通往新加坡。', ta: 'ஜோகூர், சிங்கப்பூர் வரைபடம். ஜோகூர் நகரங்களிலிருந்து காஸ்வே, இரண்டாம் இணைப்புப் பாலம் வழியாகச் சிங்கப்பூருக்குக் கோடுகள் செல்கின்றன.' },
  johor: { en: 'Johor suppliers', ms: 'Pembekal Johor', zh: '柔佛供应商', ta: 'ஜோகூர் சப்ளையர்கள்' }, sg: { en: 'Singapore buyers', ms: 'Pembeli Singapura', zh: '新加坡买家', ta: 'சிங்கப்பூர் வாங்குபவர்கள்' },
  strait: { en: 'Straits of Johor', ms: 'Selat Tebrau', zh: '柔佛海峡', ta: 'ஜோகூர் நீரிணை' },
  src: { en: 'Outlines: Natural Earth. Routes are an illustration.', ms: 'Garis sempadan: Natural Earth. Laluan ialah ilustrasi.', zh: '轮廓：Natural Earth。路线仅为示意。', ta: 'எல்லைக்கோடுகள்: Natural Earth. பாதைகள் ஒரு விளக்கம் மட்டுமே.' },
}

export function JohorMap() {
  const ref = useRef<HTMLDivElement>(null)
  const svg = useRef<SVGSVGElement>(null)
  const [on, setOn] = useState(false)
  const [still] = useState(() => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {  // start the first time the map scrolls into view; pause while it is off screen or the tab is hidden
    const el = ref.current, g = svg.current
    if (!el || !g) return
    const data: MapData = { land: [JOHOR, SG], near: NEAR, towns: TOWNS, hubs: HUBS, links: LINKS.map(l => ({ ...l, n: t(l.n) })),
      words: { johor: 'JOHOR', sg: 'SINGAPORE', strait: t(S.strait) } }
    const rest: Cam = { yaw: 0, pitch: 40, rise: 1 }
    if (still || typeof IntersectionObserver === 'undefined') { setOn(true); g.innerHTML = scene(data, rest, 99); return }
    let raf = 0, t0 = 0, seen = false, last = 0
    const aim = { x: 0, y: 0 }, cur = { x: 0, y: 0 }
    const frame = (now: number) => {
      raf = requestAnimationFrame(frame)
      if (now - last < 33) return  // about 30 frames a second is plenty for a slow camera
      last = now
      const s = (now - t0) / 1000, k = Math.min(1, s / 2.6), e = 1 - (1 - k) ** 3  // the fly-in: from high above, settling into the tilt
      cur.x += (aim.x - cur.x) * .06; cur.y += (aim.y - cur.y) * .06
      g.innerHTML = scene(data, { yaw: -18 * (1 - e) + Math.sin(s / 7) * 5 + cur.x * 9, pitch: 40 + 36 * (1 - e) - cur.y * 6, rise: e }, s)
    }
    const run = () => { if (seen && !document.hidden && !raf) { if (!t0) t0 = performance.now(); raf = requestAnimationFrame(frame) } }
    const stop = () => { cancelAnimationFrame(raf); raf = 0 }
    const o = new IntersectionObserver(([x]) => { seen = x.isIntersecting; if (seen) { setOn(true); run() } else stop() }, { threshold: .15 })
    const vis = () => (document.hidden ? stop() : run())
    const move = (ev: PointerEvent) => { const r = g.getBoundingClientRect(); aim.x = (ev.clientX - r.left) / r.width - .5; aim.y = (ev.clientY - r.top) / r.height - .5 }
    const leave = () => { aim.x = aim.y = 0 }
    g.innerHTML = scene(data, { yaw: -18, pitch: 78, rise: 0 }, 0)
    o.observe(el); document.addEventListener('visibilitychange', vis); g.addEventListener('pointermove', move); g.addEventListener('pointerleave', leave)
    return () => { stop(); o.disconnect(); document.removeEventListener('visibilitychange', vis); g.removeEventListener('pointermove', move); g.removeEventListener('pointerleave', leave) }
  }, [still])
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
      <figure className="lp-dark-glass lpm-stage relative m-0 overflow-hidden p-0">
        <svg ref={svg} viewBox="0 0 960 600" role="img" aria-label={t(S.label)} className="block h-auto w-full touch-pan-y" />
        <figcaption className="flex flex-wrap items-center gap-x-5 gap-y-1 px-5 pb-4 text-xs text-white/75">
          <span className="flex items-center gap-1.5"><i className="size-2.5 rounded-full bg-[#7fe3ff]" />{t(S.johor)}</span>
          <span className="flex items-center gap-1.5"><i className="size-2.5 rounded-full bg-[#ffc44d]" />{t(S.sg)}</span>
          <span className="ml-auto">{t(S.src)}</span>
        </figcaption>
      </figure>
    </div>
  )
}
