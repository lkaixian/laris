"""Incoterms 2020 (ICC): who does and pays what, and where risk passes, for the ten terms LARIS offers. A plain-words summary written from the ICC rules for a
buyer reading a purchase order. It is guidance, not the ICC text (the rules are a paid ICC publication) and not legal advice: status is TO VERIFY until a person
has checked it against the ICC Incoterms 2020 book. Data only: nothing here changes a price.

Each duty is 's' (seller), 'b' (buyer) or 'n' (the rule does not oblige either side to arrange it). The named place after the term is part of the term."""
TERMS = ("EXW", "FCA", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP")
SOURCE = "https://iccwbo.org/business-solutions/incoterms-rules/"
STATUS = "TO VERIFY"  # summarised from the ICC rules, not yet checked against the ICC book by a person
CHECKED_ON = "2026-12-13"

#          export  freight insurance import  duties   sea only
_ROWS = {
    "EXW": ("b", "b", "n", "b", "b", False),
    "FCA": ("s", "b", "n", "b", "b", False),
    "FOB": ("s", "b", "n", "b", "b", True),
    "CFR": ("s", "s", "n", "b", "b", True),
    "CIF": ("s", "s", "s", "b", "b", True),
    "CPT": ("s", "s", "n", "b", "b", False),
    "CIP": ("s", "s", "s", "b", "b", False),
    "DAP": ("s", "s", "n", "b", "b", False),
    "DPU": ("s", "s", "n", "b", "b", False),
    "DDP": ("s", "s", "n", "s", "s", False),
}
NAMES = {  # the place the term asks for, in plain words
    "EXW": {"en": "Ex Works (named place)", "ms": "Ex Works (tempat dinamakan)", "zh": "工厂交货（指定地点）"},
    "FCA": {"en": "Free Carrier (named place)", "ms": "Free Carrier (tempat dinamakan)", "zh": "货交承运人（指定地点）"},
    "FOB": {"en": "Free On Board (named port of shipment)", "ms": "Free On Board (pelabuhan penghantaran dinamakan)", "zh": "船上交货（指定装运港）"},
    "CFR": {"en": "Cost and Freight (named port of destination)", "ms": "Cost and Freight (pelabuhan destinasi dinamakan)", "zh": "成本加运费（指定目的港）"},
    "CIF": {"en": "Cost, Insurance and Freight (named port of destination)", "ms": "Cost, Insurance and Freight (pelabuhan destinasi dinamakan)", "zh": "成本、保险加运费（指定目的港）"},
    "CPT": {"en": "Carriage Paid To (named place of destination)", "ms": "Carriage Paid To (tempat destinasi dinamakan)", "zh": "运费付至（指定目的地）"},
    "CIP": {"en": "Carriage and Insurance Paid To (named place of destination)", "ms": "Carriage and Insurance Paid To (tempat destinasi dinamakan)", "zh": "运费和保险费付至（指定目的地）"},
    "DAP": {"en": "Delivered At Place (named place of destination)", "ms": "Delivered At Place (tempat destinasi dinamakan)", "zh": "目的地交货（指定目的地）"},
    "DPU": {"en": "Delivered at Place Unloaded (named place of destination)", "ms": "Delivered at Place Unloaded (tempat destinasi dinamakan)", "zh": "卸货地交货（指定目的地）"},
    "DDP": {"en": "Delivered Duty Paid (named place of destination)", "ms": "Delivered Duty Paid (tempat destinasi dinamakan)", "zh": "完税后交货（指定目的地）"},
}
RISK = {  # where risk of loss or damage passes from the seller to the buyer
    "EXW": {"en": "When the goods are placed at the buyer's disposal at the seller's premises or another named place, not loaded.",
            "ms": "Apabila barang diletakkan di bawah kawalan pembeli di premis penjual atau tempat lain yang dinamakan, belum dimuatkan."},
    "FCA": {"en": "When the goods are handed to the buyer's carrier at the named place (loaded onto it if that place is the seller's premises).",
            "ms": "Apabila barang diserahkan kepada pengangkut pembeli di tempat dinamakan (dimuatkan jika tempat itu premis penjual)."},
    "FOB": {"en": "When the goods are on board the vessel at the named port of shipment.",
            "ms": "Apabila barang berada di atas kapal di pelabuhan penghantaran yang dinamakan."},
    "CFR": {"en": "When the goods are on board the vessel at the port of shipment, even though the seller pays the freight to the destination port.",
            "ms": "Apabila barang berada di atas kapal di pelabuhan penghantaran, walaupun penjual membayar tambang ke pelabuhan destinasi."},
    "CIF": {"en": "When the goods are on board the vessel at the port of shipment, even though the seller pays freight and insurance to the destination port.",
            "ms": "Apabila barang berada di atas kapal di pelabuhan penghantaran, walaupun penjual membayar tambang dan insurans ke pelabuhan destinasi."},
    "CPT": {"en": "When the goods are handed to the first carrier, even though the seller pays the carriage to the named destination.",
            "ms": "Apabila barang diserahkan kepada pengangkut pertama, walaupun penjual membayar tambang ke destinasi yang dinamakan."},
    "CIP": {"en": "When the goods are handed to the first carrier, even though the seller pays carriage and insurance to the named destination.",
            "ms": "Apabila barang diserahkan kepada pengangkut pertama, walaupun penjual membayar tambang dan insurans ke destinasi yang dinamakan."},
    "DAP": {"en": "When the goods are ready for unloading on the arriving vehicle at the named place of destination. The buyer unloads.",
            "ms": "Apabila barang sedia untuk dunggah dari kenderaan yang tiba di tempat destinasi dinamakan. Pembeli yang mengunggah."},
    "DPU": {"en": "When the goods have been unloaded at the named place of destination.",
            "ms": "Apabila barang telah diunggah di tempat destinasi yang dinamakan."},
    "DDP": {"en": "When the goods are ready for unloading on the arriving vehicle at the named place of destination, with import clearance done by the seller.",
            "ms": "Apabila barang sedia untuk dunggah dari kenderaan yang tiba di tempat destinasi dinamakan, dengan pelepasan import dibuat oleh penjual."},
}
WARN = {  # the two terms people trip over
    "EXW": {"en": "Export clearance is left to the buyer. A buyer outside the seller's country often cannot do that; the ICC itself suggests FCA in that case.",
            "ms": "Pelepasan eksport diserahkan kepada pembeli. Pembeli di luar negara penjual selalunya tidak dapat berbuat demikian; ICC sendiri mencadangkan FCA dalam keadaan itu."},
    "DDP": {"en": "The seller pays the import duties and taxes of the destination country, here Malaysia, and does the import clearance. Ask the seller exactly who files the import declaration and which taxes the price includes, and keep the paperwork: you may still need it for your own records.",
            "ms": "Penjual membayar duti dan cukai import negara destinasi, iaitu Malaysia, dan membuat pelepasan import. Tanya penjual dengan tepat siapa yang memfailkan deklarasi import dan cukai mana yang termasuk dalam harga, dan simpan dokumen: anda mungkin masih memerlukannya untuk rekod sendiri."},
}
SEA_NOTE = {"en": "Sea and inland waterway transport only. Do not use it for air, road or containers handed over before loading on the ship (use FCA, CPT or CIP).",
            "ms": "Untuk pengangkutan laut dan perairan darat sahaja. Jangan gunakan untuk udara, jalan raya atau kontena yang diserahkan sebelum dimuatkan ke kapal (gunakan FCA, CPT atau CIP)."}
INSURANCE_NOTE = {"s": {"en": "The seller must insure the goods (minimum cover for CIF; wider cover for CIP) for the buyer's benefit.", "ms": "Penjual mesti menginsuranskan barang (perlindungan minimum untuk CIF; lebih luas untuk CIP) untuk faedah pembeli."},
                  "n": {"en": "No one is obliged by the rule to insure. The party who bears the risk should consider insuring.", "ms": "Tiada pihak diwajibkan oleh peraturan untuk menginsuranskan. Pihak yang menanggung risiko patut mempertimbangkan insurans."}}


def explain(term: str, place: str | None = None) -> dict:
    """The card for one term: who arranges and pays what. `place` is the named place typed on the order (echoed, never guessed)."""
    if term not in _ROWS:
        raise KeyError(term)
    ex, fr, ins, imp, dut, sea = _ROWS[term]
    return {"term": term, "name": NAMES[term], "place": place or None, "sea_only": sea,
            "who": {"export_clearance": ex, "main_freight": fr, "insurance": ins, "import_clearance": imp, "duties_and_taxes": dut},
            "risk_passes": RISK[term], "warning": WARN.get(term), "sea_note": SEA_NOTE if sea else None,
            "insurance_note": INSURANCE_NOTE["s" if ins == "s" else "n"], "source": SOURCE, "status": STATUS, "checked_on": CHECKED_ON,
            "disclaimer": {"en": "Guidance, not legal advice. Incoterms 2020 is a publication of the ICC; read the rule for the term you use.",
                           "ms": "Panduan, bukan nasihat undang-undang. Incoterms 2020 ialah terbitan ICC; baca peraturan bagi terma yang anda guna."}}
