//! Every screen as data. `view.rs` renders them; the test at the bottom checks each path against src/api/*.py.
//!
//! Field spec (space separated): `key[*][:kind][=a|b][~default][>/api/source[#rows][@value,label]]`
//! kinds: text (default), long, bool, date, pw, list (comma separated), multi (tick boxes from the source),
//! file, rows(a,b,c) (one line each, split by |), const (sent as written after ~), key (fresh idempotency key).
//! Defaults: `~today`, `~month` (first of this month).

use crate::i18n::L;

#[derive(Clone, Copy)]
pub struct Action {
    pub label: L,
    /// GET, POST, PUT, PATCH, DELETE, or FILE (a GET whose answer is saved to a file; fields become the query).
    pub method: &'static str,
    /// `{x}` comes from the row, `{p.x}` from the record the row sits in.
    pub path: &'static str,
    pub fields: &'static str,
    pub perm: &'static str,
    /// `key=a|b`: only offered when the row matches.
    pub when: &'static str,
    pub confirm: bool,
    /// Prefill from the row; a PUT sends every field, others only what changed.
    pub edit: bool,
}

const fn act(label: L, method: &'static str, path: &'static str, fields: &'static str) -> Action {
    Action {
        label,
        method,
        path,
        fields,
        perm: "",
        when: "",
        confirm: false,
        edit: false,
    }
}
const fn post(label: L, path: &'static str, fields: &'static str) -> Action {
    act(label, "POST", path, fields)
}
const fn put(label: L, path: &'static str, fields: &'static str) -> Action {
    act(label, "PUT", path, fields)
}
const fn del(label: L, path: &'static str) -> Action {
    let mut a = act(label, "DELETE", path, "");
    a.confirm = true;
    a
}
const fn file(label: L, path: &'static str, fields: &'static str) -> Action {
    act(label, "FILE", path, fields)
}

impl Action {
    pub const fn perm(mut self, p: &'static str) -> Self {
        self.perm = p;
        self
    }
    pub const fn when(mut self, w: &'static str) -> Self {
        self.when = w;
        self
    }
    pub const fn confirm(mut self) -> Self {
        self.confirm = true;
        self
    }
    pub const fn edit(mut self) -> Self {
        self.edit = true;
        self
    }
}

/// A table under a record: either a list inside it (`get` empty, `rows` = key) or its own GET.
pub struct Sub {
    pub title: L,
    pub get: &'static str,
    pub rows: &'static str,
    pub cols: &'static str,
    pub perm: &'static str,
    pub actions: &'static [Action],
}

const SUB: Sub = Sub {
    title: ("", ""),
    get: "",
    rows: "",
    cols: "",
    perm: "",
    actions: &[],
};

pub struct Screen {
    pub id: &'static str,
    pub group: usize,
    pub title: L,
    pub perm: &'static str,
    pub get: &'static str,
    /// Key holding the list; "" = the answer is the list; "." = the answer is one object.
    pub rows: &'static str,
    pub cols: &'static str,
    /// Query fields above the list.
    pub filters: &'static str,
    /// GET for the selected row.
    pub detail: &'static str,
    /// Row key holding a quote / document id that opens the document view.
    pub doc: &'static str,
    /// Show rows as a To do / Doing / Done board.
    pub board: bool,
    pub row: &'static [Action],
    pub top: &'static [Action],
    pub subs: &'static [Sub],
}

pub const SCREEN: Screen = Screen {
    id: "",
    group: 0,
    title: ("", ""),
    perm: "",
    get: "",
    rows: "",
    cols: "",
    filters: "",
    detail: "",
    doc: "",
    board: false,
    row: &[],
    top: &[],
    subs: &[],
};

const SAVE_CHANGES: L = ("Edit", "Edit");
const SEE_PHOTO: L = ("See the photo", "Lihat gambar");
const CHECK_EINVOICE: L = ("Check the e-invoice first", "Semak e-invois dahulu");
const DELETE: L = ("Delete", "Padam");
const REMOVE: L = ("Remove", "Buang");
const CONTACT_FIELDS: &str = "name* contact email attention ssm_no sst_no address:long notes:long referred_by";
const NEW_CUSTOMER: &str = "role:const~customer name* contact email attention ssm_no sst_no address:long notes:long referred_by";
const NEW_SUPPLIER: &str = "role:const~supplier name* contact email attention ssm_no sst_no address:long notes:long";

/// Actions on one customer or supplier document (the quote view and nothing else).
pub const DOC_ACTIONS: &[Action] = &[
    // supplier documents
    post(("Mark parsed", "Tanda telah dibaca"), "/api/documents/{id}/transition", "to:const~parsed").when("status=received"),
    post(("Mark reviewed", "Tanda telah disemak"), "/api/documents/{id}/transition", "to:const~reviewed").when("status=parsed"),
    post(
        ("Approve supplier quote", "Lulus sebut harga pembekal"),
        "/api/documents/{id}/transition",
        "to:const~accepted",
    )
    .perm("promote_to_cost_book")
    .when("status=reviewed&direction=in")
    .confirm(),
    post(
        ("Add prices to cost book", "Tambah harga ke buku kos"),
        "/api/documents/{id}/transition",
        "to:const~in_cost_book",
    )
    .perm("promote_to_cost_book")
    .when("status=accepted&direction=in")
    .confirm(),
    post(
        ("Reject supplier quote", "Tolak sebut harga pembekal"),
        "/api/documents/{id}/transition",
        "to:const~rejected reason",
    )
    .perm("promote_to_cost_book")
    .when("status=received|parsed|reviewed&direction=in")
    .confirm(),
    // customer quotes
    post(("Approve quote", "Lulus sebut harga"), "/api/documents/{id}/transition", "to:const~approved")
        .perm("approve_quotes")
        .when("status=draft&direction=out")
        .confirm(),
    post(
        ("Send to customer", "Hantar kepada pelanggan"),
        "/api/documents/{id}/send",
        "channel*=email|whatsapp|telegram message:long",
    )
    .perm("approve_quotes")
    .when("status=approved|sent|read&direction=out")
    .confirm(),
    post(("Send from my WhatsApp", "Hantar dari WhatsApp saya"), "/api/documents/{id}/whatsapp", "").perm("approve_quotes").when("status=approved|sent|read&direction=out"),
    post(
        ("Record customer accepted", "Rekod pelanggan setuju"),
        "/api/documents/{id}/transition",
        "to:const~accepted",
    )
    .perm("approve_quotes")
    .when("status=sent|read&direction=out")
    .confirm(),
    post(
        ("Record customer rejected", "Rekod pelanggan menolak"),
        "/api/documents/{id}/transition",
        "to:const~rejected reason",
    )
    .perm("approve_quotes")
    .when("status=sent|read&direction=out")
    .confirm(),
    post(("Create job", "Cipta kerja"), "/api/documents/{id}/transition", "to:const~job_created")
        .perm("approve_quotes")
        .when("status=accepted&direction=out")
        .confirm(),
    post(("Cancel quote", "Batalkan sebut harga"), "/api/documents/{id}/transition", "to:const~cancelled reason")
        .perm("approve_quotes")
        .when("status=draft|approved&direction=out")
        .confirm(),
    post(("Create customer link", "Cipta pautan pelanggan"), "/api/documents/{id}/accept-link", "")
        .perm("approve_quotes")
        .when("status=sent|read|approved&direction=out"),
    post(("Create sales order", "Cipta pesanan jualan"), "/api/chain/from-quote/{id}", "to*=so|cpo~so ref")
        .perm("manage_contacts")
        .when("status=accepted|job_created&direction=out"),
    post(("Make a new version", "Buat versi baharu"), "/api/documents/{id}/revise", "lines*:rows(description,qty,uom,unit_price,discount_pct,id)~{lines}")
        .perm("owner")
        .when("status=draft|approved|sent|read|rejected|expired&direction=out"),
    put(("Upgrades and add-ons", "Naik taraf dan tambahan"), "/api/documents/{id}/options", "options:rows(kind,name,details,price)~{options}").perm("owner").when("status=draft&direction=out"),
    post(("Ask for a discount", "Minta diskaun"), "/api/documents/{id}/discount", "pct* reason")
        .perm("manage_contacts")
        .when("status=draft&direction=out"),
    post(("Decide discount", "Putuskan diskaun"), "/api/documents/{id}/discount/decide", "approve:bool")
        .perm("owner")
        .when("status=draft&direction=out"),
    post(("Update to current prices", "Kemas kini kepada harga semasa"), "/api/documents/{id}/reprice", "")
        .perm("owner")
        .when("status=draft|approved|sent|read&direction=out")
        .confirm(),
    file(("Save PDF", "Simpan PDF"), "/api/documents/{id}/export", "format:const~pdf variant:const~customer").when("direction=out"),
    file(("Save XLSX", "Simpan XLSX"), "/api/documents/{id}/export", "format:const~xlsx variant:const~customer").when("direction=out"),
    file(("Save CSV", "Simpan CSV"), "/api/documents/{id}/export", "format:const~csv variant:const~customer").when("direction=out"),
    file(
        ("Save internal XLSX (cost)", "Simpan XLSX dalaman (kos)"),
        "/api/documents/{id}/export",
        "format:const~xlsx variant:const~internal",
    )
    .perm("export_documents+view_costs")
    .when("direction=out"),
    file(("Save materials list", "Simpan senarai bahan"), "/api/export/bom.xlsx", "quote_id:const~{id}")
        .perm("export_documents+view_costs")
        .when("direction=out"),
    file(("Save purchase order CSV", "Simpan CSV pesanan belian"), "/api/export/po.csv", "quote_id:const~{id}")
        .perm("export_documents+view_costs")
        .when("direction=out"),
    post(("Add delivery photo", "Tambah gambar penghantaran"), "/api/deal-docs/{id}/proof", "photo*:file lat lng").perm("issue_delivery").when("stage=delivery_order"),
    put(("Change currency", "Tukar mata wang"), "/api/documents/{id}/currency", "currency rate").perm("owner").when("status=draft"),
    act(("Suggest prices", "Cadangkan harga"), "GET", "/api/documents/{id}/price-suggestions", "").perm("owner").when("status=draft"),
];

pub const DOC_SUBS: &[Sub] = &[
    Sub {
        title: ("History", "Sejarah"),
        get: "/api/documents/{id}/timeline",
        rows: "events",
        cols: "at kind title actor detail",
        perm: "view_audit",
        ..SUB
    },
    Sub {
        title: ("Versions", "Versi"),
        get: "/api/documents/{id}/versions",
        rows: "versions",
        cols: "doc_no status total created_at",
        perm: "",
        ..SUB
    },
];

pub const LINE_ACTIONS: &[Action] = &[post(
    ("Edit line", "Edit baris"),
    "/api/documents/{p.id}/lines/{id}",
    "item_key qty unit_price uom needs_review:bool",
)
.perm("upload_documents")
.when("is_header=false")
.edit()];

const DEAL_DOC_ACTIONS: &[Action] = &[
    file(("Save PDF", "Simpan PDF"), "/api/deal-docs/{id}/pdf", "").perm("record_payments"),
    post(("Send to customer", "Hantar kepada pelanggan"), "/api/deal-docs/{id}/send", "channel=email|telegram|whatsapp")
        .perm("record_payments")
        .confirm(),
    post(("Delivery sign link", "Pautan tandatangan penghantaran"), "/api/deal-docs/{id}/delivery-link", "")
        .perm("issue_delivery")
        .when("kind=delivery_order"),
    post(("Send the sign link to the customer", "Hantar pautan tandatangan kepada pelanggan"), "/api/deal-docs/{id}/delivery-link?send=1", "")
        .perm("issue_delivery")
        .when("kind=delivery_order&status=issued"),
    act(CHECK_EINVOICE, "GET", "/api/deal-docs/{id}/einvoice", "").perm("owner").when("kind=invoice|credit_note"),
    post(("Submit e-invoice", "Hantar e-invois"), "/api/deal-docs/{id}/einvoice/submit", "")
        .perm("owner")
        .when("kind=invoice|credit_note")
        .confirm(),
    post(("Void", "Batalkan"), "/api/deal-docs/{id}/void", "reason*").perm("void_documents").confirm(),
];

pub static SCREENS: &[Screen] = &[
    // ---------------------------------------------------------------- Work
    Screen { id: "home", title: ("Home", "Utama"), get: "/api/dashboard", rows: ".", ..SCREEN },
    Screen {
        id: "inbox",
        title: ("Enquiries", "Pertanyaan"),
        perm: "manage_contacts",
        get: "/api/inbox",
        rows: "enquiries",
        cols: "customer text channel assignee waiting_minutes late doc_no created_at",
        doc: "doc_id",
        row: &[
            post(("Draft a quote", "Draf sebut harga"), "/api/inbox/{id}/draft", ""),
            post(("Assign", "Tugaskan"), "/api/inbox/{id}", "assigned_to>/api/inbox#people").edit(),
            post(("Mark answered", "Tanda sudah dijawab"), "/api/inbox/{id}", "action:const~replied"),
            post(("Close", "Tutup"), "/api/inbox/{id}", "action:const~close").confirm(),
        ],
        top: &[post(("Read a file or screenshot", "Baca fail atau tangkapan skrin"), "/api/enquiries/read", "file*:file").perm("manage_contacts"), post(("New quote", "Sebut harga baharu"), "/api/enquiries/simulate", "customer* text*:long channel:const~upload").perm("manage_contacts")],
        subs: &[
            Sub { title: ("Answers from your form", "Jawapan daripada borang anda"), rows: "form_items", cols: "label value", ..SUB },
            Sub { title: ("Pictures from your form", "Gambar daripada borang anda"), rows: "form_photos", cols: "label", actions: &[act(SEE_PHOTO, "GET", "/api/forms/files/{id}", "")], ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "tracker",
        title: ("Quotes", "Sebut harga"),
        get: "/api/tracker",
        rows: "sent",
        cols: "doc_no party status total issued_on valid_until",
        doc: "id",
        top: &[post(("Type a quote yourself", "Taip sebut harga sendiri"), "/api/documents/quote", "customer* lines*:rows(description,qty,uom,unit_price,discount_pct,unit_cost)").perm("owner"), post(("Import a sent quote", "Import sebut harga yang dihantar"), "/api/documents/import-sent", "customer* sent_on:date file:file text:long").perm("owner")],
        ..SCREEN
    },
    Screen {
        id: "supplier-docs",
        title: ("Supplier documents", "Dokumen pembekal"),
        get: "/api/tracker",
        rows: "received",
        cols: "doc_no party kind status total issued_on",
        doc: "id",
        top: &[
            post(("Upload a document", "Muat naik dokumen"), "/api/documents/ingest", "file:file text:long supplier kind*=quotation|receipt|invoice~quotation").perm("upload_documents"),
            post(("Import a price list", "Import senarai harga"), "/api/import/price-list/preview", "file*:file").perm("upload_documents"),
            post(("Key in by hand", "Taip sendiri"), "/api/documents/manual", "supplier* kind*=quotation|receipt|invoice~quotation doc_no issued_on:date lines*:rows(description,qty,uom,unit_price)").perm("upload_documents"),
        ],
        ..SCREEN
    },
    Screen {
        id: "customers",
        title: ("Customers", "Pelanggan"),
        get: "/api/contacts?role=customer",
        cols: "name contact phone email documents value last_activity",
        detail: "/api/contacts/{id}",
        row: &[act(("Their prices", "Harga mereka"), "GET", "/api/customers/{id}/prices", ""), act(("What else to offer", "Apa lagi boleh ditawar"), "GET", "/api/contacts/{id}/upsell", "").perm("manage_contacts"), 
            post(SAVE_CHANGES, "/api/contacts/{id}", CONTACT_FIELDS).perm("manage_contacts").edit(),
            put(("Credit limit", "Had kredit"), "/api/contacts/{id}/credit", "credit_limit payment_terms_days").perm("owner"),
            put(("E-invoice details", "Butiran e-invois"), "/api/contacts/{id}/einvoice", "tin postcode city state_code").perm("manage_contacts").edit(),
            post(("Check tax number with LHDN", "Semak nombor cukai dengan LHDN"), "/api/contacts/{id}/einvoice/verify", "").perm("owner"),
            post(("Account link", "Pautan akaun"), "/api/contacts/{id}/account-link", "").perm("manage_contacts"),
            del(("Remove account link", "Buang pautan akaun"), "/api/contacts/{id}/account-link").perm("manage_contacts"),
            post(("Redeem points", "Tebus mata"), "/api/contacts/{id}/loyalty/redeem", "points* note*").perm("record_payments"),
            post(("Adjust points", "Laraskan mata"), "/api/contacts/{id}/loyalty/adjust", "points* note*").perm("owner"),
            file(("Save their data", "Simpan data mereka"), "/api/parties/{id}/export", "").perm("owner"),
            post(("Erase personal data", "Padam data peribadi"), "/api/parties/{id}/erase", "").perm("erase_party").confirm(),
        ],
        top: &[
            post(("Add customer", "Tambah pelanggan"), "/api/contacts", NEW_CUSTOMER).perm("manage_contacts"),
            post(("Import customers", "Import pelanggan"), "/api/import/contacts/preview", "file*:file").perm("manage_contacts"),
            file(("Export contacts CSV", "Eksport CSV kenalan"), "/api/export/contacts.csv", "").perm("export_contacts"),
        ],
        subs: &[
            Sub { title: ("Recent documents", "Dokumen terkini"), rows: "recent_documents", cols: "doc_no status total issued_on", ..SUB },
            Sub { title: ("Credit", "Kredit"), get: "/api/contacts/{id}/credit", rows: ".", perm: "record_payments", ..SUB },
            Sub { title: ("Profile", "Profil"), get: "/api/contacts/{id}/profile", rows: ".", perm: "manage_contacts", ..SUB },
            Sub { title: ("Loyalty points", "Mata kesetiaan"), get: "/api/contacts/{id}/loyalty", rows: ".", perm: "manage_contacts", ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "claims",
        title: ("Payments to check", "Bayaran untuk disemak"),
        perm: "record_payments",
        get: "/api/payment-claims",
        cols: "customer label what amount method paid_on reference",
        row: &[
            post(
                ("The money arrived", "Wang sudah masuk"),
                "/api/jobs/{job_id}/payments",
                "amount*~{amount} method*=cash|transfer|duitnow|ewallet|cheque|card|other~{method} purpose*=deposit|balance~{what} paid_on*:date~{paid_on} reference~{reference} claim_id:const~{id} idempotency_key:key",
            )
            .perm("record_payments"),
            act(("See the slip", "Lihat slip"), "GET", "/api/payment-claims/{id}/slip", "").when("has_slip=true"),
            post(("Not received", "Belum diterima"), "/api/payment-claims/{id}/refuse", "reason*:long").perm("record_payments"),
        ],
        ..SCREEN
    },
    Screen {
        id: "shops",
        title: ("Orders from other LARIS shops", "Pesanan daripada kedai LARIS lain"),
        perm: "manage_contacts",
        get: "/api/shops",
        cols: "name host created_at",
        top: &[post(("Connect a shop", "Sambung sebuah kedai"), "/api/shops", "supplier_link*").perm("owner")],
        row: &[del(("Disconnect", "Putuskan sambungan"), "/api/shops/{id}").perm("owner").confirm()],
        subs: &[Sub {
            title: ("Their orders to you", "Pesanan mereka kepada anda"),
            get: "/api/shops/{id}/orders",
            rows: ".",
            cols: "doc_no status total expected_on supplier_date",
            perm: "manage_contacts",
            actions: &[post(("Add to my orders and confirm", "Tambah ke pesanan saya dan sahkan"), "/api/shops/{p.id}/orders/{id}/take", "delivery_date*:date~{expected_on} note").perm("owner").when("taken=")],
        }],
        ..SCREEN
    },
    Screen {
        id: "receivables",
        title: ("Money owed", "Wang tertunggak"),
        perm: "record_payments",
        get: "/api/receivables/aging",
        rows: "invoices",
        cols: "invoice_no customer due_on days_overdue bucket balance",
        top: &[post(("Read a payment slip", "Baca slip bayaran"), "/api/payments/propose-from-slip", "image*:file").perm("record_payments"), post(("Check a bank statement", "Semak penyata bank"), "/api/bank/preview", "file*:file").perm("owner"), 
            post(("Send reminders", "Hantar peringatan"), "/api/receivables/reminders/run", "dry_run:bool~true").perm("owner").confirm(),
            file(("Export CSV", "Eksport CSV"), "/api/receivables/aging.csv", ""),
        ],
        subs: &[Sub { title: ("Reminders sent", "Peringatan dihantar"), get: "/api/jobs/{job_id}/reminders", ..SUB }],
        ..SCREEN
    },
    Screen {
        id: "recurring",
        title: ("Recurring invoices", "Invois berulang"),
        perm: "record_payments",
        get: "/api/recurring",
        cols: "customer title amount every_months next_on auto active",
        row: &[
            post(("Raise invoice now", "Keluarkan invois sekarang"), "/api/recurring/{id}/run", "").perm("owner").confirm(),
            post(("Change", "Ubah"), "/api/recurring/{id}", "auto:bool active:bool").perm("owner").edit(),
        ],
        top: &[post(("Add", "Tambah"), "/api/recurring", "party_id*>/api/contacts?role=customer title* amount* every_months~1 next_on*:date~today").perm("owner")],
        ..SCREEN
    },
    Screen {
        id: "jobs",
        title: ("Jobs", "Kerja"),
        get: "/api/jobs",
        cols: "label customer total due_on assignee priority status",
        board: true,
        doc: "quote_id",
        row: &[act(("Customer credit", "Kredit pelanggan"), "GET", "/api/jobs/{id}/credit", "").perm("manage_contacts"), post(("Give a credit note", "Beri nota kredit"), "/api/jobs/{id}/credit-notes", "amount* reason* refund_method=cash|transfer|duitnow|ewallet|cheque|card|other refund_reference refunded_on:date").perm("owner").confirm(), 
            post(("Start", "Mula"), "/api/jobs/{id}", "status:const~doing").perm("manage_contacts").when("status=todo"),
            post(("Mark done", "Tanda siap"), "/api/jobs/{id}", "status:const~done").perm("manage_contacts").when("status=todo|doing"),
            post(("Reopen", "Buka semula"), "/api/jobs/{id}", "status:const~doing").perm("manage_contacts").when("status=done"),
            post(SAVE_CHANGES, "/api/jobs/{id}", "due_on:date priority=low|normal|high assignee_id>/api/inbox#people notes:long").perm("manage_contacts").edit(),
            post(("Add comment", "Tambah komen"), "/api/jobs/{id}/comments", "body*:long").perm("manage_contacts"),
            post(("Add stages", "Tambah peringkat"), "/api/jobs/{id}/stages", "stages*:rows(name)").perm("manage_contacts"),
            post(("Return or rework", "Pemulangan atau kerja semula"), "/api/jobs/{id}/returns", "kind*=return|rework reason*:long").perm("manage_contacts"),
            post(("Record payment", "Rekod bayaran"), "/api/jobs/{id}/payments", "amount*~{due_amount} method*=cash|transfer|duitnow|ewallet|cheque|card|other purpose*=deposit|balance~{due_for} paid_on*:date~today reference idempotency_key:key").perm("record_payments"),
            act(("Payment QR", "QR bayaran"), "GET", "/api/jobs/{id}/pay-qr", "").perm("record_payments"),
            post(("Online deposit link", "Pautan deposit dalam talian"), "/api/jobs/{id}/deposit-link", "").perm("record_payments"),
            post(("Check online deposit", "Semak deposit dalam talian"), "/api/jobs/{id}/deposit/check", "").perm("record_payments"),
            post(("Issue proforma", "Keluarkan proforma"), "/api/jobs/{id}/proforma", "deposit_pct~{agreed_pct}").perm("issue_proforma").confirm(),
            post(("Create delivery order", "Cipta pesanan penghantaran"), "/api/jobs/{id}/delivery-orders", "override_reason").perm("issue_delivery").confirm(),
            post(("Issue invoice", "Keluarkan invois"), "/api/jobs/{id}/invoice", "due_on:date override_reason").perm("issue_invoice").confirm(),
            post(("Credit note", "Nota kredit"), "/api/jobs/{id}/credit-notes", "amount* reason* refund_method=cash|transfer|duitnow|ewallet|cheque|card|other refund_reference refunded_on:date").perm("owner").confirm(),
            post(("Release credit hold", "Lepaskan sekatan kredit"), "/api/jobs/{id}/credit-release", "").perm("owner").confirm(),
            post(("Tracking link", "Pautan jejak"), "/api/jobs/{id}/track-link", "").perm("manage_contacts"),
            del(("Remove tracking link", "Buang pautan jejak"), "/api/jobs/{id}/track-link").perm("manage_contacts"),
        ],
        top: &[post(("New job", "Kerja baharu"), "/api/jobs", "title* customer_id>/api/contacts?role=customer amount due_on:date assignee_id>/api/inbox#people priority=low|normal|high~normal notes:long").perm("manage_contacts")],
        subs: &[
            Sub { title: ("Order documents", "Dokumen pesanan"), get: "/api/jobs/{id}/chain", rows: "documents", cols: "kind doc_no status total issued_at sending", perm: "record_payments", actions: DEAL_DOC_ACTIONS },
            Sub {
                title: ("Payments", "Bayaran"),
                get: "/api/jobs/{id}/chain",
                rows: "payments",
                cols: "paid_on amount is_refund method purpose reference reversed",
                perm: "record_payments",
                actions: &[post(("Reverse", "Terbalikkan"), "/api/payments/{id}/reverse", "reason*").perm("void_documents").when("reversed=false").confirm()],
            },
            Sub {
                title: ("Stages", "Peringkat"),
                get: "/api/jobs/{id}/stages",
                cols: "seq name status qc_result by done_at",
                actions: &[
                    post(("Start or finish", "Mula atau siap"), "/api/stages/{id}", "action*=start|done qc_result=pass|fail note photo:file").perm("manage_contacts"),
                    act(SEE_PHOTO, "GET", "/api/stages/{id}/photo", "").when("has_photo=true"),
                    del(DELETE, "/api/stages/{id}").perm("manage_contacts"),
                ],
                ..SUB
            },
            Sub { title: ("Delivery photos", "Gambar penghantaran"), get: "/api/jobs/{id}/proofs", cols: "created_at doc_no", perm: "issue_delivery", actions: &[act(SEE_PHOTO, "GET", "/api/delivery-proofs/{id}/photo", "")], ..SUB },
            Sub { title: ("Comments", "Komen"), get: "/api/jobs/{id}/comments", cols: "created_at by body", ..SUB },
            Sub {
                title: ("Returns", "Pemulangan"),
                get: "/api/jobs/{id}/returns",
                cols: "created_at kind reason resolution closed_at",
                actions: &[post(("Close", "Tutup"), "/api/returns/{id}/close", "resolution*:long").perm("manage_contacts")],
                ..SUB
            },
            Sub { title: ("Stock reserved", "Stok dikhaskan"), get: "/api/stock/jobs/{id}", ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "capacity",
        title: ("Capacity", "Kapasiti"),
        perm: "manage_contacts",
        get: "/api/capacity",
        rows: "bookings",
        cols: "day job hours resource_id",
        row: &[del(REMOVE, "/api/capacity/bookings/{id}").perm("manage_contacts")],
        top: &[
            post(("Book time", "Tempah masa"), "/api/capacity/bookings", "resource_id*>/api/capacity#resources job_id*>/api/capacity#jobs@id,label day*:date~today hours*").perm("manage_contacts"),
            post(("Add machine or person", "Tambah mesin atau orang"), "/api/capacity/resources", "name* kind*=machine|staff hours_per_day*~8").perm("manage_contacts"),
        ],
        ..SCREEN
    },
    Screen {
        id: "machines",
        title: ("Machines and people", "Mesin dan orang"),
        perm: "manage_contacts",
        get: "/api/capacity",
        rows: "resources",
        cols: "name kind hours_per_day",
        row: &[del(REMOVE, "/api/capacity/resources/{id}").perm("owner")],
        ..SCREEN
    },
    Screen {
        id: "route",
        title: ("Delivery route", "Laluan penghantaran"),
        perm: "issue_delivery",
        get: "/api/route",
        cols: "label customer phone address",
        ..SCREEN
    },
    Screen {
        id: "track",
        title: ("Schedule", "Jadual"),
        get: "/api/track?limit=200",
        rows: "items",
        cols: "kind ref party stage_label days_in_stage heat overdue due_on total",
        filters: "kind=all|quote|supplier_doc|rfq|listing~all q",
        ..SCREEN
    },
    Screen {
        id: "followups",
        title: ("Follow-ups", "Susulan"),
        perm: "manage_followups",
        get: "/api/followups",
        cols: "doc_no customer status days_waiting heat suggested_text",
        doc: "document_id",
        row: &[
            post(("Send", "Hantar"), "/api/followups/{id}", "action:const~send").confirm(),
            post(("Skip", "Langkau"), "/api/followups/{id}", "action:const~skip").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "reorders",
        title: ("Reorder requests", "Permintaan pesan semula"),
        perm: "manage_contacts",
        get: "/api/reorder-requests",
        cols: "doc_no customer copy_of created_at",
        doc: "id",
        ..SCREEN
    },
    Screen {
        id: "search",
        title: ("Search", "Carian"),
        get: "/api/search",
        rows: ".",
        filters: "q*",
        ..SCREEN
    },
    Screen {
        id: "assistant",
        title: ("Assistant", "Pembantu"),
        get: "/api/assistant/suggestions",
        rows: ".",
        ..SCREEN
    },
    // ---------------------------------------------------------------- Suppliers
    Screen {
        id: "shipping",
        group: 1,
        title: ("Shipping companies", "Syarikat penghantaran"),
        perm: "manage_contacts",
        get: "/api/shipping/directory",
        rows: "companies",
        cols: "name country services licences_verified_on referral_fee",
        // Recommended: licences checked by LARIS, then the on-time record. Community: ratings from real shipments. Same companies, a different order.
        filters: "view=recommended|community~recommended",
        ..SCREEN
    },
    Screen {
        id: "suppliers",
        group: 1,
        title: ("Supplier directory", "Direktori pembekal"),
        perm: "view_costs|manage_contracts",
        get: "/api/suppliers",
        cols: "name contact state standing contract_status reliability avg_lead_days last_order_on",
        detail: "/api/suppliers/{id}",
        row: &[
            post(SAVE_CHANGES, "/api/contacts/{id}", "name* contact email attention address:long notes:long").perm("manage_contacts").edit(),
            put(("Supplier profile", "Profil pembekal"), "/api/suppliers/{id}/profile", "state categories:list certs:list payment_days standing=normal|preferred|blocked on_time_pct distance_km").perm("manage_contacts").edit(),
            put(("Bank details", "Butiran bank"), "/api/suppliers/{id}/payment", "bank_details:long").perm("owner"),
            post(("Add a payment QR", "Tambah QR bayaran"), "/api/suppliers/{id}/payment/codes", "photo*:file label").perm("owner"),
            act(("How to pay them", "Cara membayar mereka"), "GET", "/api/suppliers/{id}/payment", "").perm("record_payments"),
            post(("Portal link", "Pautan portal"), "/api/suppliers/{id}/portal-link", "").perm("owner"),
            del(("Remove portal link", "Buang pautan portal"), "/api/suppliers/{id}/portal-link").perm("owner"),
        ],
        top: &[post(("Add supplier", "Tambah pembekal"), "/api/contacts", NEW_SUPPLIER).perm("manage_contacts+edit_supplier_contacts")],
        subs: &[
            Sub { title: ("Prices offered", "Harga ditawarkan"), rows: "offers", cols: "product_name pack_label pack_size tiers lead_days valid_until", actions: &[post(("Add to cost book", "Tambah ke buku kos"), "/api/offers/{id}/to-cost-book", "").perm("owner").confirm()], ..SUB },
            Sub { title: ("Contracts", "Kontrak"), rows: "contracts", cols: "name state start end days_left", ..SUB },
            Sub { title: ("Purchases", "Belian"), rows: "purchases", cols: "bought_on product_name qty amount status", ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "stock",
        group: 1,
        title: ("Stock", "Stok"),
        perm: "manage_contacts",
        get: "/api/stock",
        rows: "items",
        cols: "name item_key uom available on_hand reorder_point",
        row: &[
            post(("Receive, use, count or move", "Terima, guna, kira atau pindah"), "/api/stock/items/{id}/move", "action*=receive|use|count|transfer qty* location_id>/api/stock#locations to_location_id>/api/stock#locations batch expires_on:date note"),
            put(SAVE_CHANGES, "/api/stock/items/{id}", "name* reorder_point reorder_qty barcode").edit(),
            post(("Order from supplier", "Pesan daripada pembekal"), "/api/stock/items/{id}/reorder", "vendor_id*>/api/stock#vendors qty* unit_price").perm("owner").confirm(),
        ],
        top: &[
            post(("Add item", "Tambah item"), "/api/stock/items", "item_key* name* uom* reorder_point reorder_qty barcode"),
            post(("Add location", "Tambah lokasi"), "/api/stock/locations", "name*"),
        ],
        subs: &[
            Sub { title: ("Lots", "Lot"), rows: "lots", cols: "location batch expires_on qty", ..SUB },
            Sub { title: ("Movements", "Pergerakan"), get: "/api/stock/items/{id}/moves", cols: "created_at kind qty location batch note by", ..SUB },
        ],
        ..SCREEN
    },
    Screen { id: "forecast", group: 1, title: ("Stock forecast", "Ramalan stok"), perm: "manage_contacts", get: "/api/stock/forecast", cols: "name uom available per_week weeks_left lead_days suggested_point", ..SCREEN },
    Screen {
        id: "catalog",
        group: 1,
        title: ("Catalog photos", "Foto katalog"),
        get: "/api/listings",
        cols: "party_name note source_channel items to_review created_at",
        detail: "/api/listings/{id}",
        top: &[post(("Read a photo file", "Baca fail foto"), "/api/listings", "image*:file supplier_id>/api/contacts?role=supplier note").perm("manage_catalog")],
        subs: &[Sub {
            title: ("Products", "Produk"),
            rows: "items",
            cols: "position description sku price currency status stock_qty",
            actions: &[
                act(("Confirm", "Sahkan"), "PATCH", "/api/listings/{p.id}/items/{id}", "status:const~confirmed").perm("manage_catalog"),
                act(("Discard", "Buang"), "PATCH", "/api/listings/{p.id}/items/{id}", "status:const~discarded").perm("manage_catalog").confirm(),
                act(SAVE_CHANGES, "PATCH", "/api/listings/{p.id}/items/{id}", "description sku sizes:list price item_key stock_qty category").perm("manage_catalog").edit(),
                post(("Ask suppliers", "Tanya pembekal"), "/api/listings/{p.id}/items/{id}/ask", "supplier_ids*:multi>/api/contacts?role=supplier description note").perm("ask_suppliers"),
                put(("Show in shop", "Papar di kedai"), "/api/catalog/items/{id}/shop", "shown:bool~true").perm("owner"),
            ],
            ..SUB
        }],
        ..SCREEN
    },
    Screen {
        id: "catalog-products",
        group: 1,
        title: ("Catalog products", "Produk katalog"),
        get: "/api/catalog/items?limit=300",
        cols: "description category category_suggestion price sku stock_qty status",
        filters: "q category suggested:bool uncategorised:bool",
        row: &[
            post(("Put in a category", "Letak dalam kategori"), "/api/catalog/items/move", "item_ids:const~[{id}] category>/api/catalog/categories#categories@name,name").perm("manage_catalog"),
            post(("Use the suggested category", "Guna kategori yang dicadangkan"), "/api/catalog/items/accept-suggestions", "item_ids:const~[{id}]").perm("manage_catalog").when("category_suggestion!="),
            act(SAVE_CHANGES, "PATCH", "/api/listings/{listing_id}/items/{id}", "description sku sizes:list price item_key stock_qty category").perm("manage_catalog").edit(),
            put(("Show in shop", "Papar di kedai"), "/api/catalog/items/{id}/shop", "shown:bool~true").perm("owner"),
            act(("Discard", "Buang"), "PATCH", "/api/listings/{listing_id}/items/{id}", "status:const~discarded").perm("manage_catalog").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "categories",
        group: 1,
        title: ("Catalog categories", "Kategori katalog"),
        get: "/api/catalog/categories",
        rows: "categories",
        cols: "name count",
        row: &[
            post(("Rename", "Namakan semula"), "/api/catalog/categories/rename", "old:const~{name} new*").perm("manage_catalog"),
            post(DELETE, "/api/catalog/categories/delete", "name:const~{name}").perm("manage_catalog").confirm(),
        ],
        top: &[post(("Add", "Tambah"), "/api/catalog/categories", "name*").perm("manage_catalog")],
        ..SCREEN
    },
    Screen {
        id: "products",
        group: 1,
        title: ("Compare prices", "Banding harga"),
        perm: "view_costs|manage_contracts",
        get: "/api/products",
        cols: "name base_uom category coverage",
        top: &[
            post(("Add product", "Tambah produk"), "/api/products", "name* base_uom*=kg|l|pc|m category item_key").perm("manage_contacts"),
            put(("Add a supplier price", "Tambah harga pembekal"), "/api/offers", "supplier_id*>/api/suppliers product_id*>/api/products pack_label~pack pack_size~1 tiers*:rows(min_packs,price) lead_days~1 valid_until:date").perm("manage_contacts"),
        ],
        subs: &[Sub { title: ("Where to buy (1 unit)", "Di mana hendak beli (1 unit)"), get: "/api/products/{id}/compare?qty=1", rows: ".", ..SUB }],
        ..SCREEN
    },
    Screen { id: "alerts", group: 1, title: ("Cost changes", "Perubahan kos"), perm: "view_costs", get: "/api/alerts/stale-costs", cols: "quote_no customer item_key old_cost current_cost margin_delta status", doc: "quote_id", ..SCREEN },
    Screen { id: "outdated", group: 1, title: ("Quotes to reprice", "Sebut harga perlu dikira semula"), perm: "view_costs", get: "/api/quotes/outdated", cols: "doc_no customer status", doc: "quote_id", ..SCREEN },
    Screen { id: "costs", group: 1, title: ("Cost book", "Buku kos"), perm: "view_costs", get: "/api/cost-items", cols: "item_key uom unit_cost supplier source_doc_no effective_date", ..SCREEN },
    Screen {
        id: "ask",
        group: 1,
        title: ("Request quotes", "Minta sebut harga"),
        perm: "ask_suppliers",
        get: "/api/rfq",
        cols: "description note created_at",
        top: &[post(("Ask suppliers", "Tanya pembekal"), "/api/rfq", "image*:file description* note supplier_ids*:multi>/api/contacts?role=supplier")],
        subs: &[Sub {
            title: ("Replies", "Balasan"),
            rows: "replies",
            cols: "supplier_name status unit_price min_qty text",
            actions: &[post(("Accept price", "Terima harga"), "/api/rfq/{p.id}/replies/{reply_id}/accept", "item_key*").perm("promote_to_cost_book").when("status=ready|needs_review").confirm()],
            ..SUB
        }],
        ..SCREEN
    },
    Screen {
        id: "buying",
        group: 1,
        title: ("Orders (PO and sales orders)", "Pesanan (PO dan pesanan jualan)"),
        get: "/api/chain",
        cols: "kind doc_no party status total created_at",
        filters: "kind=all|cpo|so|spo|grn~all",
        detail: "/api/chain/{id}",
        row: &[
            post(("Change status", "Tukar status"), "/api/chain/{id}/transition", "to* reason").perm("manage_contacts").confirm(),
            post(("Make a sales order", "Jadikan pesanan jualan"), "/api/chain/{id}/convert", "to:const~so").perm("manage_contacts").when("kind=cpo").confirm(),
            post(("Receive goods", "Terima barang"), "/api/chain/{id}/receive", "lines*:rows(no,qty,defective) note:long").perm("manage_contacts").when("kind=spo"),
            act(("Check the self-billed e-invoice", "Semak e-invois bil sendiri"), "GET", "/api/chain/{id}/self-billed", "").perm("owner").when("kind=spo"),
            post(("Send the self-billed e-invoice", "Hantar e-invois bil sendiri"), "/api/chain/{id}/self-billed/submit", "").perm("owner").when("kind=spo").confirm(),
        ],
        top: &[post(("New order", "Pesanan baharu"), "/api/chain", "kind*=cpo|so|spo customer_id*>/api/contacts lines*:rows(description,qty,uom,unit_price) ref discount_pct sst_rate note:long").perm("manage_contacts"), post(("Compare supplier quotes", "Banding sebut harga pembekal"), "/api/chain/buy/compare", "quotes*:rows(supplier,total,lead_days,on_time_pct)").perm("manage_contacts"), post(("Work out a margin", "Kira margin"), "/api/chain/buy/margin", "sell_total* cost_total* target_pct*").perm("manage_contacts")],
        ..SCREEN
    },
    Screen {
        id: "payables",
        group: 1,
        title: ("Bills to pay", "Bil perlu dibayar"),
        perm: "view_costs",
        get: "/api/bills",
        rows: "bills",
        cols: "supplier bill_no po_no due_on days_late amount balance",
        row: &[
            post(("I have paid", "Saya sudah bayar"), "/api/bills/{id}/payments", "amount*~{balance} method*=transfer|duitnow|cash|cheque|card|other paid_on*:date~today reference idempotency_key:key").perm("record_expenses"),
            post(("Take back this bill", "Tarik balik bil ini"), "/api/bills/{id}/void", "reason*").perm("owner").confirm(),
        ],
        top: &[
            post(("Add a bill for an order", "Tambah bil untuk pesanan"), "/api/bills", "po_id*>/api/chain?kind=spo bill_no* amount* billed_on*:date~today due_on:date note").perm("record_expenses"),
            post(("Add another bill", "Tambah bil lain"), "/api/bills", "supplier_id*>/api/contacts?role=supplier bill_no* amount* billed_on*:date~today due_on:date note").perm("record_expenses"),
        ],
        ..SCREEN
    },
    Screen {
        id: "contracts",
        group: 1,
        title: ("Contracts", "Kontrak"),
        perm: "view_costs|manage_contracts",
        get: "/api/contracts",
        cols: "name supplier_name state start end days_left value",
        detail: "/api/contracts/{id}",
        row: &[
            post(("Change state", "Tukar keadaan"), "/api/contracts/{id}/transition", "to*=draft|pending_approval|active|expiring|renewal|renewed|expired|terminated reason").confirm(),
            post(("Acknowledge reminder", "Akui peringatan"), "/api/contracts/{id}/acknowledge", "").perm("manage_contracts"),
        ],
        subs: &[Sub { title: ("Renewal pack", "Pek pembaharuan"), get: "/api/contracts/{id}/renewal-pack", rows: ".", ..SUB }],
        ..SCREEN
    },
    Screen {
        id: "purchases",
        group: 1,
        title: ("Off-contract purchases", "Belian luar kontrak"),
        perm: "view_costs|manage_contracts",
        get: "/api/purchases/pending",
        cols: "product_name supplier_name qty amount bought_on reason",
        row: &[
            post(("Approve", "Lulus"), "/api/purchases/{id}/decide?approve=true", "").confirm(),
            post(("Reject", "Tolak"), "/api/purchases/{id}/decide?approve=false", "").confirm(),
        ],
        top: &[post(("Record purchase", "Rekod belian"), "/api/purchases", "product_id*>/api/products supplier_id*>/api/suppliers qty* amount* reason")],
        ..SCREEN
    },
    Screen {
        id: "portal",
        group: 1,
        title: ("Supplier portal updates", "Kemas kini portal pembekal"),
        perm: "view_costs",
        get: "/api/portal-updates",
        cols: "vendor product pack_label min_packs old_price price note created_at",
        row: &[
            post(("Approve", "Lulus"), "/api/portal-updates/{id}/decide", "approve:const~true").perm("owner").confirm(),
            post(("Reject", "Tolak"), "/api/portal-updates/{id}/decide", "approve:const~false").perm("owner").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "contacts",
        group: 1,
        title: ("Address book", "Buku alamat"),
        get: "/api/contacts",
        cols: "name role contact phone email last_activity",
        detail: "/api/contacts/{id}",
        row: &[post(SAVE_CHANGES, "/api/contacts/{id}", CONTACT_FIELDS).perm("manage_contacts").edit()],
        top: &[post(("Add contact", "Tambah kenalan"), "/api/contacts", "role*=customer|supplier|contractor name* contact email address:long notes:long").perm("manage_contacts")],
        ..SCREEN
    },
    // ---------------------------------------------------------------- Insight
    Screen {
        id: "revenue",
        group: 2,
        title: ("Revenue", "Hasil"),
        perm: "view_revenue+view_costs",
        get: "/api/revenue",
        rows: ".",
        filters: "from*:date~month to*:date~today",
        top: &[post(("Read a receipt", "Baca resit"), "/api/expenses/propose-from-receipt", "image*:file").perm("record_expenses"), post(("Add running cost", "Tambah kos operasi"), "/api/expenses", "spent_on*:date~today category*=rent|wages|utilities|transport|marketing|tax|other amount* note").perm("record_expenses")],
        subs: &[Sub {
            title: ("Running costs", "Kos operasi"),
            rows: "expense_rows",
            cols: "on category amount note",
            actions: &[post(("Void", "Batalkan"), "/api/expenses/{id}/void", "reason*").perm("owner").confirm()],
            ..SUB
        }],
        ..SCREEN
    },
    Screen {
        id: "cashflow",
        group: 2,
        title: ("Cash flow forecast", "Ramalan aliran tunai"),
        perm: "view_revenue+view_costs",
        get: "/api/cashflow",
        rows: "weeks",
        cols: "from in out closing",
        ..SCREEN
    },
    Screen { id: "profit", group: 2, title: ("Job profit", "Untung kerja"), perm: "view_revenue+view_costs", get: "/api/profitability", cols: "ref customer status sales materials expenses actual_cost actual_profit materials_missing", ..SCREEN },
    Screen {
        id: "reports",
        group: 2,
        title: ("Business report", "Laporan perniagaan"),
        perm: "view_business_report+view_costs+view_revenue",
        get: "/api/reports",
        rows: ".",
        filters: "period*=week|last_week|month~week",
        ..SCREEN
    },
    Screen {
        id: "targets",
        group: 2,
        title: ("Report targets", "Sasaran laporan"),
        perm: "view_business_report+view_costs+view_revenue",
        get: "/api/reports/targets",
        rows: ".",
        top: &[put(SAVE_CHANGES, "/api/reports/targets", "revenue_month margin_pct profit_month cac runway_months cash_on_hand").perm("set_report_targets").edit()],
        ..SCREEN
    },
    Screen { id: "margin", group: 2, title: ("Margin report", "Laporan margin"), perm: "view_reports", get: "/api/reports/margin", rows: ".", filters: "days~7", ..SCREEN },
    Screen { id: "health", group: 2, title: ("Business health", "Kesihatan perniagaan"), perm: "view_business_report+view_revenue", get: "/api/insights/health", rows: ".", ..SCREEN },
    Screen { id: "staff", group: 2, title: ("Staff activity", "Aktiviti staf"), perm: "owner", get: "/api/insights/staff", rows: "people", cols: "name open overdue done on_time enquiries_answered first_answer_minutes quotes_sent quotes_won", filters: "days~30", ..SCREEN },
    Screen { id: "outcomes", group: 2, title: ("Won and lost", "Menang dan kalah"), perm: "manage_followups", get: "/api/insights/outcomes", cols: "doc_no customer status value category", rows: "quotes", filters: "days~90", doc: "id", row: &[put(("Set reason", "Tetapkan sebab"), "/api/documents/{id}/outcome-reason", "category*=price|timing|competitor|product|relationship|no_reply|other")], ..SCREEN },
    Screen { id: "repeat", group: 2, title: ("Due to order again", "Patut pesan semula"), perm: "manage_contacts", get: "/api/insights/repeat", cols: "name last_on days_between days_since_last orders value", ..SCREEN },
    Screen { id: "quiet", group: 2, title: ("Quiet customers", "Pelanggan senyap"), perm: "manage_contacts", get: "/api/insights/quiet", cols: "name last_on days_since_last orders value", filters: "days~90", ..SCREEN },
    Screen { id: "leads", group: 2, title: ("Best leads", "Prospek terbaik"), perm: "manage_followups", get: "/api/insights/leads", cols: "doc_no customer value sent_on read earlier_orders score", ..SCREEN },
    Screen { id: "anomalies", group: 2, title: ("Unusual items", "Item luar biasa"), perm: "view_costs", get: "/api/insights/anomalies", rows: ".", filters: "days~90", ..SCREEN },
    Screen {
        id: "accounting",
        group: 2,
        title: ("Accounting export", "Eksport perakaunan"),
        perm: "record_payments",
        get: "/api/accounting/formats",
        cols: "label mapped",
        top: &[file(("Export", "Eksport"), "/api/accounting/export", "kind*=invoices|payments~invoices format*=generic|xero|quickbooks~generic from*:date~month to*:date~today account_code tax_label")],
        ..SCREEN
    },
    Screen {
        id: "bukku",
        group: 2,
        title: ("Send to Bukku", "Hantar ke Bukku"),
        perm: "record_payments",
        get: "/api/bukku",
        rows: "problems",
        cols: "doc_no kind note",
        top: &[post(("Send to Bukku now", "Hantar ke Bukku sekarang"), "/api/bukku/send", "")],
        ..SCREEN
    },
    Screen { id: "sst", group: 2, title: ("SST summary", "Ringkasan SST"), perm: "record_payments", get: "/api/accounting/sst", rows: ".", filters: "from*:date~month to*:date~today", ..SCREEN },
    Screen {
        id: "waste",
        group: 2,
        title: ("Waste", "Pembaziran"),
        perm: "manage_contacts",
        get: "/api/waste",
        rows: "entries",
        filters: "days~30",
        row: &[del(DELETE, "/api/waste/{id}").perm("owner")],
        top: &[post(("Record waste", "Rekod pembaziran"), "/api/waste", "item* qty* uom* reason*=error|damaged|expired|offcut|rework|other cost note wasted_on:date~today").perm("manage_contacts+view_costs")],
        ..SCREEN
    },
    Screen { id: "feedback", group: 2, title: ("Customer feedback", "Maklum balas pelanggan"), perm: "manage_contacts", get: "/api/feedback", rows: "latest", ..SCREEN },
    // ---------------------------------------------------------------- Governance
    Screen {
        id: "activity",
        group: 3,
        title: ("Activity log", "Log aktiviti"),
        perm: "view_audit",
        get: "/api/audit/search?limit=200",
        rows: "items",
        cols: "at actor entity event",
        filters: "q actor module from:date to:date",
        detail: "/api/audit/{id}",
        top: &[
            act(("Count by day", "Kira ikut hari"), "GET", "/api/audit/days", ""),
            file(("Export CSV", "Eksport CSV"), "/api/audit/export", "format:const~csv").perm("export_audit"),
            file(("Export PDF", "Eksport PDF"), "/api/audit/export", "format:const~pdf").perm("export_audit"),
        ],
        ..SCREEN
    },
    Screen {
        id: "team",
        group: 3,
        title: ("Team", "Pasukan"),
        perm: "owner",
        get: "/api/users",
        cols: "name username role_name active has_password telegram_linked",
        row: &[
            post(SAVE_CHANGES, "/api/users/{id}", "name* role_id>/api/roles#roles active:bool password:pw").edit(),
            post(("Telegram link", "Pautan Telegram"), "/api/users/{id}/telegram-link", ""),
            del(("Unlink Telegram", "Nyahpaut Telegram"), "/api/users/{id}/telegram-link"),
            del(("Reset two-step sign-in", "Tetap semula log masuk dua langkah"), "/api/users/{id}/2fa"),
        ],
        top: &[post(("Add person", "Tambah orang"), "/api/users", "name* username* role_id*>/api/roles#roles password*:pw")],
        ..SCREEN
    },
    Screen {
        id: "invites",
        group: 3,
        title: ("Invitations", "Jemputan"),
        perm: "owner",
        get: "/api/invites",
        cols: "email role_name status invited_by_name created_at expires_at",
        row: &[
            post(("Send again", "Hantar semula"), "/api/invites/{id}/resend", "").when("status=pending|expired"),
            del(("Revoke", "Batalkan"), "/api/invites/{id}").when("status=pending"),
        ],
        top: &[post(("Invite by email", "Jemput melalui e-mel"), "/api/invites", "email* role_id*>/api/roles#roles")],
        ..SCREEN
    },
    Screen {
        id: "roles",
        group: 3,
        title: ("Roles", "Peranan"),
        perm: "owner",
        get: "/api/roles",
        rows: "roles",
        cols: "name users",
        row: &[
            act(SAVE_CHANGES, "PATCH", "/api/roles/{id}", "name permissions:multi>/api/roles#catalog@key,label").edit(),
            del(DELETE, "/api/roles/{id}").when("is_system=false"),
        ],
        top: &[post(("New role", "Peranan baharu"), "/api/roles", "name* permissions:multi>/api/roles#catalog@key,label")],
        ..SCREEN
    },
    Screen {
        id: "closing",
        group: 4,
        title: ("Delete this business", "Padam perniagaan ini"),
        perm: "owner",
        get: "/api/me/business/deletion",
        rows: ".",
        top: &[
            post(("E-mail me the code", "E-melkan kod kepada saya"), "/api/me/business/deletion/code", "password*:pw").when("delete_after=&method=email"),
            post(("Delete my business", "Padam perniagaan saya"), "/api/me/business/deletion", "password*:pw code*").when("delete_after=").confirm(),
            act(("Keep my business", "Kekalkan perniagaan saya"), "DELETE", "/api/me/business/deletion", "").when("delete_after!="),
        ],
        ..SCREEN
    },
    Screen {
        id: "privacy",
        group: 3,
        title: ("Privacy officer", "Pegawai privasi"),
        perm: "owner",
        get: "/api/settings/privacy",
        rows: ".",
        top: &[post(SAVE_CHANGES, "/api/settings/privacy", "dpo_name dpo_email dpo_phone").edit()],
        ..SCREEN
    },
    Screen {
        id: "breaches",
        group: 3,
        title: ("Data breaches", "Pelanggaran data"),
        perm: "owner",
        get: "/api/privacy/breaches",
        rows: "incidents",
        cols: "detected_at summary status notifiable hours_left",
        row: &[post(("Update", "Kemas kini"), "/api/privacy/breaches/{id}", "summary:long status=open|closed").edit()],
        top: &[post(("Record a breach", "Rekod pelanggaran"), "/api/privacy/breaches", "detected_at* summary*:long data_types:list people_affected significant_harm:bool notes:long")],
        ..SCREEN
    },
    Screen {
        id: "erasure",
        group: 3,
        title: ("Erasure requests", "Permintaan pemadaman"),
        perm: "owner",
        get: "/api/privacy/requests",
        row: &[
            post(("Erase", "Padam"), "/api/privacy/requests/{id}", "action:const~erase").when("status=pending").confirm(),
            post(("Dismiss", "Ketepikan"), "/api/privacy/requests/{id}", "action:const~dismiss").when("status=pending").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "ai-activity",
        group: 3,
        title: ("AI activity", "Aktiviti AI"),
        get: "/api/ai/activity",
        rows: "recent",
        filters: "days~30",
        top: &[act(("This month's use", "Penggunaan bulan ini"), "GET", "/api/ai/usage", "")],
        ..SCREEN
    },
    // ---------------------------------------------------------------- Platform
    Screen {
        id: "account",
        group: 4,
        title: ("Account", "Akaun"),
        get: "/api/me/sessions",
        cols: "user_agent created_at last_seen_at current",
        row: &[del(("Sign out that device", "Log keluar peranti itu"), "/api/me/sessions/{id}").when("current=false")],
        top: &[
            post(("Change password", "Tukar kata laluan"), "/api/me/password", "current*:pw new*:pw"),
            post(("Confirm it's me: e-mail me a code", "Sahkan ini saya: e-melkan kod"), "/api/me/confirm/start", "way:const~email"),
            post(("Confirm it's me: enter a code", "Sahkan ini saya: masukkan kod"), "/api/me/confirm", "code*"),
            post(("Change my email", "Tukar e-mel saya"), "/api/me/email", "email* password*:pw"),
            post(("Finish changing my email", "Selesai menukar e-mel saya"), "/api/me/email/confirm", "email* code*"),
            post(("Sign out other devices", "Log keluar peranti lain"), "/api/me/sessions/revoke-others", "").confirm(),
            act(("Two-step status", "Status dua langkah"), "GET", "/api/me/2fa", ""),
            post(("Set up two-step", "Sediakan dua langkah"), "/api/me/2fa/setup", "password*:pw code"),
            post(("Switch two-step on", "Hidupkan dua langkah"), "/api/me/2fa/enable", "code*"),
            post(("Switch two-step off", "Matikan dua langkah"), "/api/me/2fa/disable", "password*:pw code*").confirm(),
            post(("E-mail me a sign-in code", "E-melkan kod log masuk kepada saya"), "/api/me/2fa/email/send", "password*:pw code"),
            post(("Switch e-mailed code on", "Hidupkan kod e-mel"), "/api/me/2fa/email/enable", "code*"),
            post(("Switch e-mailed code off", "Matikan kod e-mel"), "/api/me/2fa/email/disable", "password*:pw code*").confirm(),
            post(("New recovery codes", "Kod pemulihan baharu"), "/api/me/2fa/recovery", "password*:pw code").confirm(),
            act(("Paired phones", "Telefon dipasangkan"), "GET", "/api/me/app", ""),
            post(("Pair a phone", "Pasangkan telefon"), "/api/me/app/pair", "password*:pw code"),
            post(("Switch phone approval on", "Hidupkan kelulusan telefon"), "/api/me/app/enable", "password*:pw code"),
            post(("Switch phone approval off", "Matikan kelulusan telefon"), "/api/me/app/disable", "password*:pw code").confirm(),
            post(("Link my Telegram", "Pautkan Telegram saya"), "/api/me/telegram-link", ""),
            del(("Unlink my Telegram", "Nyahpaut Telegram saya"), "/api/me/telegram-link"),
        ],
        ..SCREEN
    },
    Screen {
        id: "api-keys",
        group: 4,
        title: ("API keys", "Kunci API"),
        perm: "owner",
        get: "/api/settings/api-keys",
        row: &[del(("Revoke", "Batalkan"), "/api/settings/api-keys/{id}")],
        top: &[post(("New key", "Kunci baharu"), "/api/settings/api-keys", "name*")],
        ..SCREEN
    },
    Screen {
        id: "webhooks",
        group: 4,
        title: ("Webhooks", "Webhook"),
        perm: "owner",
        get: "/api/webhooks-out",
        cols: "url failures last_error",
        row: &[del(REMOVE, "/api/webhooks-out/{id}")],
        top: &[post(("Add webhook", "Tambah webhook"), "/api/webhooks-out", "url*")],
        ..SCREEN
    },
    Screen { id: "usage", group: 4, title: ("Usage", "Penggunaan"), perm: "owner", get: "/api/usage", rows: ".", ..SCREEN },
    Screen {
        id: "licence",
        group: 4,
        title: ("Licence", "Lesen"),
        get: "/api/license",
        rows: ".",
        top: &[
            post(("Enter licence key", "Masukkan kunci lesen"), "/api/license", "key*:long").perm("owner"),
            post(("Ask for a licence", "Minta lesen"), "/api/license/request", "plan*=starter|standard|pro seats*~3 note:long").perm("owner"),
            post(("Use the offered licence", "Guna lesen yang ditawarkan"), "/api/license/accept-offer", "").perm("owner").when("has_offer=true").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "plans",
        group: 4,
        title: ("Plans and prices", "Pelan dan harga"),
        get: "/api/license/plans",
        rows: "plans",
        cols: "name price seats quotes_month",
        row: &[
            post(("See what it costs today", "Lihat kos hari ini"), "/api/license/quote", "plan:const~{key} period*=month|year~month").perm("owner").when("key=starter|standard|pro"),
            post(("Choose this plan", "Pilih pelan ini"), "/api/license/checkout", "plan:const~{key} period*=month|year~month").perm("owner").when("key=starter|standard|pro").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "bills",
        group: 4,
        title: ("Plan bills", "Bil pelan"),
        perm: "owner",
        get: "/api/license/billing",
        rows: "bills",
        cols: "no status plan period amount_sen due_at paid_at",
        top: &[
            post(("Check for a payment", "Semak bayaran"), "/api/license/billing/check", ""),
            post(("Keep the plan going", "Teruskan pelan"), "/api/license/renewal", "on:const~true"),
            post(("Stop the next bills", "Hentikan bil seterusnya"), "/api/license/renewal", "on:const~false").confirm(),
        ],
        ..SCREEN
    },
    Screen { id: "status", group: 4, title: ("System status", "Status sistem"), perm: "owner", get: "/api/system/health", rows: ".", ..SCREEN },
    Screen {
        id: "templates",
        group: 4,
        title: ("Document templates", "Templat dokumen"),
        perm: "owner",
        get: "/api/settings/doc-templates",
        rows: "stages",
        cols: "stage filename uploaded_at size",
        row: &[
            act(("Upload Word file", "Muat naik fail Word"), "PUT", "/api/settings/doc-templates/{stage}", "file*:file"),
            file(("Save starter file", "Simpan fail permulaan"), "/api/settings/doc-templates/{stage}/starter", ""),
            del(REMOVE, "/api/settings/doc-templates/{stage}"),
        ],
        ..SCREEN
    },
    Screen {
        id: "field-proposals",
        group: 4,
        title: ("New fields", "Medan baharu"),
        perm: "decide_field_proposals",
        get: "/api/field-proposals",
        cols: "key sample_values status",
        row: &[post(("Decide", "Putuskan"), "/api/field-proposals/{id}/decide", "decision*=approve|ignore type=text|number|integer|date|select|boolean~text label").when("status=pending")],
        ..SCREEN
    },
    Screen {
        id: "einvoices",
        group: 4,
        title: ("E-invoice submissions", "Penghantaran e-invois"),
        perm: "owner",
        get: "/api/einvoice",
        row: &[
            post(("Refresh status", "Muat semula status"), "/api/einvoice/{id}/refresh", ""),
            post(("Cancel e-invoice", "Batalkan e-invois"), "/api/einvoice/{id}/cancel", "reason*").confirm(),
        ],
        top: &[post(("Consolidated e-invoice", "E-invois disatukan"), "/api/einvoice/consolidated", "month* dry_run:bool~true").confirm()],
        ..SCREEN
    },
    // ---------------------------------------------------------------- Settings
    Screen {
        id: "settings",
        group: 5,
        title: ("Business details", "Butiran perniagaan"),
        perm: "owner",
        get: "/api/settings",
        rows: ".",
        cols: "display_name ssm_no address bank_details sst_registered sst_no issuer_email issuer_phone time_zone",
        top: &[post(SAVE_CHANGES, "/api/settings", "display_name ssm_no address:long bank_details:long sst_registered:bool sst_no issuer_email issuer_phone time_zone").edit()],
        ..SCREEN
    },
    Screen {
        id: "quote-rules",
        group: 5,
        title: ("Quote rules", "Peraturan sebut harga"),
        perm: "owner",
        get: "/api/settings",
        rows: ".",
        cols: "min_margin_pct quote_validity_days quote_payment_terms quote_terms_text doc_language",
        top: &[post(SAVE_CHANGES, "/api/settings", "min_margin_pct quote_validity_days quote_payment_terms:long quote_terms_text:long doc_language=en|ms|zh|ta").edit()],
        ..SCREEN
    },
    Screen {
        id: "numbers",
        group: 5,
        title: ("Numbers on your papers", "Nombor pada dokumen anda"),
        perm: "owner",
        get: "/api/settings/numbers",
        cols: "kind example format restart next_number",
        row: &[put(("Change how it is numbered", "Ubah cara penomboran"), "/api/settings/numbers/{kind}", "format restart=year|month|never next_number").edit()],
        ..SCREEN
    },
    Screen {
        id: "paper",
        group: 5,
        title: ("Logo, chop and letterhead", "Logo, cop dan kepala surat"),
        perm: "owner",
        get: "/api/settings",
        rows: ".",
        cols: "logo_data_url chop_data_url letterhead_data_url brand_color",
        top: &[post(SAVE_CHANGES, "/api/settings", "logo_data_url:image chop_data_url:image letterhead_data_url:image brand_color").edit()],
        ..SCREEN
    },
    Screen {
        id: "layout",
        group: 5,
        title: ("What your papers show", "Isi dokumen anda"),
        perm: "owner",
        // drawn by layout.rs, which asks for the paper that is chosen
        get: "/api/settings",
        rows: ".",
        row: &[
            post(("Match my paper (AI)", "Padankan dokumen saya (AI)"), "/api/settings/doc-layout/{kind}/match", "image*:file"),
            file(("Save a sample PDF", "Simpan PDF contoh"), "/api/settings/doc-layout/{kind}/preview", ""),
        ],
        ..SCREEN
    },
    Screen {
        id: "sst-return",
        group: 2,
        title: ("SST filing", "Pemfailan SST"),
        perm: "owner",
        get: "/api/gov/sst",
        rows: ".",
        // drawn by pages::sst, which knows this order
        row: &[
            act(("Show the figures", "Papar angka"), "GET", "/api/gov/sst/worksheet?start={start}", ""),
            file(("Save as CSV", "Simpan CSV"), "/api/gov/sst/worksheet.csv?start={start}", ""),
            file(("Save as PDF", "Simpan PDF"), "/api/gov/sst/worksheet.pdf?start={start}", "lang*=en|ms|zh|ta~en"),
            put(("January-February, March-April, ...", "Januari-Februari, Mac-April, ..."), "/api/gov/sst", "parity:const~#1"),
            put(("February-March, April-May, ...", "Februari-Mac, April-Mei, ..."), "/api/gov/sst", "parity:const~#2"),
        ],
        ..SCREEN
    },
    Screen {
        id: "features",
        group: 5,
        title: ("Which parts you use", "Bahagian yang anda guna"),
        perm: "owner",
        get: "/api/settings/features",
        rows: ".",
        row: &[put(SAVE_CHANGES, "/api/settings/features", "off:const~[{off}]")],
        ..SCREEN
    },
    Screen {
        id: "imports",
        group: 4,
        title: ("Customer imports", "Import pelanggan lalu"),
        perm: "manage_contacts",
        get: "/api/import/contacts",
        cols: "created_at added updated skipped undone_at",
        row: &[post(("Undo", "Batalkan"), "/api/import/contacts/{id}/undo", "").when("can_undo=true").confirm()],
        ..SCREEN
    },
    Screen {
        id: "mail-words",
        group: 5,
        title: ("Your own words in emails", "Kata-kata anda dalam e-mel"),
        perm: "owner",
        get: "/api/settings/mail-words",
        rows: ".",
        row: &[put(("Change the words", "Tukar kata-kata"), "/api/settings/mail-words", "kind:const~{kind} text:long~{text}").perm("owner")],
        ..SCREEN
    },
    Screen { id: "storage", group: 4, title: ("Storage", "Storan"), perm: "owner", get: "/api/storage", rows: ".", ..SCREEN },
    Screen { id: "channels", group: 5, title: ("WhatsApp", "WhatsApp"), perm: "owner", get: "/api/settings/whatsapp", rows: ".", top: &[
            post(("Connect WhatsApp", "Sambung WhatsApp"), "/api/settings/whatsapp/connect", "phone_number_id* token*:pw app_secret*:pw"),
            post(("Disconnect", "Putuskan"), "/api/settings/whatsapp/disconnect", "").when("connected=true").confirm(),
        ], ..SCREEN },
    Screen {
        id: "telegram",
        group: 5,
        title: ("Telegram bot", "Bot Telegram"),
        perm: "owner",
        get: "/api/settings/telegram",
        rows: ".",
        top: &[
            post(("Connect a bot", "Sambung bot"), "/api/settings/telegram/connect", "token*:pw"),
            post(("Disconnect", "Putuskan"), "/api/settings/telegram/disconnect", "").when("has_bot=true").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "bot",
        group: 5,
        title: ("Bot messages", "Mesej bot"),
        perm: "owner",
        get: "/api/settings/telegram/bot-settings",
        rows: ".",
        top: &[post(SAVE_CHANGES, "/api/settings/telegram/bot-settings", "welcome:long help:long language=auto|en|ms quick_replies:list reactions:bool").edit()],
        ..SCREEN
    },
    Screen { id: "currency", group: 5, title: ("Quote currency", "Mata wang sebut harga"), perm: "owner", get: "/api/settings/quote-currency", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/quote-currency", "currency source=typed|bnm|link rate link field flip:bool").edit(), post(("Get today's rate now", "Dapatkan kadar hari ini"), "/api/settings/quote-currency/refresh", "").when("source=bnm|link"), post(("Try a rate link", "Cuba pautan kadar"), "/api/settings/quote-currency/read", "currency*~{currency} link")], ..SCREEN },
    Screen { id: "price-rules", group: 5, title: ("Price rules", "Peraturan harga"), perm: "owner", get: "/api/settings/price-rules", rows: ".", ..SCREEN },
    Screen { id: "auto-followups", group: 5, title: ("Automatic follow-ups", "Susulan automatik"), perm: "owner", get: "/api/settings/followup-auto", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/followup-auto", "enabled:bool daily_max max_value").edit()], ..SCREEN },
    Screen { id: "reminders", group: 5, title: ("Payment reminders", "Peringatan bayaran"), perm: "owner", get: "/api/settings/payment-reminders", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/payment-reminders", "enabled:bool").edit()], ..SCREEN },
    Screen { id: "briefing", group: 5, title: ("Morning briefing", "Taklimat pagi"), perm: "owner", get: "/api/settings/briefing", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/briefing", "enabled:bool note:long lines:multi=due_today|late|overdue|waiting|followups|permits").edit()], ..SCREEN },
    Screen { id: "web-form", group: 5, title: ("Web enquiry form", "Borang pertanyaan web"), perm: "owner", get: "/api/settings/web-form", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/web-form", "enabled:bool").edit()], ..SCREEN },
    Screen {
        id: "booking",
        group: 5,
        title: ("Bookings", "Tempahan"),
        perm: "manage_contacts",
        get: "/api/booking",
        rows: "slots",
        cols: "starts_at minutes name phone email booked_at",
        row: &[
            post(("Free this slot", "Kosongkan slot"), "/api/booking/slots/{id}/free", "").confirm(),
            del(REMOVE, "/api/booking/slots/{id}"),
        ],
        top: &[
            post(("Add slots", "Tambah slot"), "/api/booking/slots", "starts_at* minutes*~60 weeks~1"),
            put(("Booking page on or off", "Hidup atau matikan halaman tempahan"), "/api/settings/booking", "enabled:bool").perm("owner"),
        ],
        ..SCREEN
    },
    Screen { id: "shop", group: 5, title: ("Online shop", "Kedai dalam talian"), perm: "owner", get: "/api/shop", rows: ".", ..SCREEN },
    Screen { id: "review", group: 5, title: ("Review requests", "Permintaan ulasan"), perm: "owner", get: "/api/settings/review-request", rows: ".", cols: "enabled url sent missed last_at", top: &[put(SAVE_CHANGES, "/api/settings/review-request", "enabled:bool url").edit()], ..SCREEN },
    Screen { id: "loyalty", group: 5, title: ("Loyalty points", "Mata kesetiaan"), perm: "owner", get: "/api/settings/loyalty", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/loyalty", "enabled:bool points_per_rm rm_per_point min_redeem").edit()], ..SCREEN },
    Screen { id: "duitnow", group: 5, title: ("Payment QR codes", "Kod QR bayaran"), perm: "owner", get: "/api/settings/duitnow", rows: "codes", cols: "label merchant bank as_is", top: &[
        post(("Add a payment QR", "Tambah QR bayaran"), "/api/settings/duitnow", "photo*:file label"),
    ], row: &[
        put(SAVE_CHANGES, "/api/settings/duitnow/{id}", "label as_is:bool").edit(),
        del(REMOVE, "/api/settings/duitnow/{id}"),
    ], ..SCREEN },
    Screen { id: "einvoice-settings", group: 5, title: ("E-invoice setup", "Tetapan e-invois"), perm: "owner", get: "/api/settings/einvoice", rows: ".", top: &[put(SAVE_CHANGES, "/api/settings/einvoice", "tin* msic* msic_desc state* postcode* city* tax_type~01 production:bool").edit(), post(("Check my tax number with LHDN", "Semak nombor cukai saya dengan LHDN"), "/api/einvoice/verify/self", "").perm("owner")], ..SCREEN },
    Screen {
        id: "billplz",
        group: 5,
        title: ("Online payments (Billplz)", "Bayaran dalam talian (Billplz)"),
        perm: "owner",
        get: "/api/settings/billplz",
        rows: ".",
        top: &[
            put(SAVE_CHANGES, "/api/settings/billplz", "api_key*:pw x_signature*:pw sandbox:bool"),
            del(REMOVE, "/api/settings/billplz"),
        ],
        ..SCREEN
    },
    Screen {
        id: "ip-allowlist",
        group: 5,
        title: ("Allowed network addresses", "Alamat rangkaian dibenarkan"),
        perm: "owner",
        get: "/api/settings/ip-allowlist",
        rows: ".",
        top: &[put(SAVE_CHANGES, "/api/settings/ip-allowlist", "addresses:list").edit()],
        ..SCREEN
    },
    Screen {
        id: "two-step",
        group: 5,
        title: ("Two-step for everybody", "Dua langkah untuk semua"),
        perm: "owner",
        get: "/api/settings/two-step",
        rows: ".",
        top: &[
            put(("Ask everybody for it", "Minta daripada semua orang"), "/api/settings/two-step", "required:const~true").when("required=false").confirm(),
            put(("Leave it to each person", "Biar setiap orang memilih"), "/api/settings/two-step", "required:const~false").when("required=true").confirm(),
        ],
        ..SCREEN
    },
    Screen {
        id: "known-devices",
        group: 5,
        title: ("Approved devices", "Peranti diluluskan"),
        perm: "owner",
        get: "/api/settings/devices",
        rows: ".",
        top: &[
            put(("Let only approved devices sign in", "Benarkan hanya peranti yang diluluskan"), "/api/settings/devices", "on:const~true").when("on=false").confirm(),
            put(("Let any device sign in", "Benarkan mana-mana peranti"), "/api/settings/devices", "on:const~false").when("on=true").confirm(),
        ],
        subs: &[Sub {
            title: ("Devices", "Peranti"),
            rows: "devices",
            cols: "device person status ip created_at",
            actions: &[
                post(("Approve", "Luluskan"), "/api/settings/devices/{id}", "approve:const~true").when("status=waiting|refused"),
                post(("Refuse", "Tolak"), "/api/settings/devices/{id}", "approve:const~false").when("status=waiting|approved&current=false").confirm(),
                del(REMOVE, "/api/settings/devices/{id}").when("current=false"),
            ],
            ..SUB
        }],
        ..SCREEN
    },
    Screen {
        id: "permits",
        group: 5,
        title: ("Permits and licences", "Permit dan lesen"),
        perm: "owner",
        get: "/api/permits",
        cols: "name doc_type number expires_on days_left file_name",
        row: &[
            post(("Attach the document", "Lampirkan dokumen"), "/api/permits/{id}/file", "file*:file"),
            file(("Save the document", "Simpan dokumen"), "/api/permits/{id}/file", "").when("file_name!="),
            del(("Remove the document", "Buang dokumen"), "/api/permits/{id}/file").when("file_name!="),
            del(DELETE, "/api/permits/{id}"),
        ],
        top: &[
            post(("Add permit", "Tambah permit"), "/api/permits", "name* doc_type*=ssm_certificate|sst_registration|bank_letter|insurance|iso_certificate|safety_certificate|other~other number expires_on:date"),
            post(("New calendar feed link", "Pautan suapan kalendar baharu"), "/api/settings/calendar-feed", "").confirm(),
            del(("Remove calendar feed", "Buang suapan kalendar"), "/api/settings/calendar-feed"),
        ],
        ..SCREEN
    },
    Screen {
        id: "agenda",
        group: 0,
        title: ("Week plan", "Rancangan minggu"),
        get: "/api/jobs/agenda",
        rows: ".",
        ..SCREEN
    },
    Screen {
        id: "print3d",
        group: 0,
        title: ("3D print quote", "Sebut harga cetakan 3D"),
        perm: "manage_contacts",
        get: "/api/print3d/options",
        rows: ".",
        top: &[
            post(("Price a model", "Harga satu model"), "/api/print3d/estimate", "file*:file unit=mm|cm|inch~mm"),
            post(("Make a draft quote", "Buat draf sebut harga"), "/api/print3d/quote", "file*:file unit=mm|cm|inch~mm customer*"),
        ],
        ..SCREEN
    },
    Screen { id: "scorecards", group: 1, title: ("Supplier scorecards", "Kad skor pembekal"), get: "/api/suppliers/scorecards", cols: "name orders on_time_pct defective_lines price_changes price_change_pct", ..SCREEN },
    Screen { id: "supplier-summary", group: 1, title: ("Spending and contracts", "Perbelanjaan dan kontrak"), get: "/api/suppliers/summary", rows: ".", ..SCREEN },
    Screen { id: "nudges", group: 1, title: ("Worth a contract", "Berbaloi dikontrak"), get: "/api/purchases/nudges", cols: "product_name count spend est_saving", ..SCREEN },
    Screen { id: "value", group: 2, title: ("What LARIS saved you", "Apa yang LARIS jimatkan"), perm: "view_business_report", get: "/api/insights/value", rows: ".", ..SCREEN },
    Screen {
        id: "readiness",
        group: 2,
        title: ("Set-up checklist", "Senarai semak persediaan"),
        perm: "owner",
        get: "/api/insights/readiness",
        rows: ".",
        top: &[post(("Keep today's result", "Simpan keputusan hari ini"), "/api/insights/readiness/snapshot", "")],
        subs: &[Sub { title: ("Week by week", "Minggu demi minggu"), get: "/api/insights/readiness/history", cols: "week_of score done total median_quote_minutes on_time_pct chain_pct", ..SUB }],
        ..SCREEN
    },
    Screen {
        id: "sectors",
        group: 2,
        title: ("Ready for each sector", "Kesediaan setiap sektor"),
        perm: "owner",
        get: "/api/readiness/packs",
        cols: "name done total",
        subs: &[Sub {
            title: ("What these buyers ask for", "Apa yang pembeli ini minta"),
            rows: "checks",
            cols: "label state why",
            actions: &[
                put(("Yes, we do this", "Ya, kami buat"), "/api/readiness/packs/{p.id}/{key}", "answer:const~true").when("kind=declared"),
                put(("Not yet", "Belum lagi"), "/api/readiness/packs/{p.id}/{key}", "answer:const~false").when("kind=declared&state=ok"),
            ],
            ..SUB
        }],
        ..SCREEN
    },
    Screen { id: "target-sectors", group: 5, title: ("Sectors you sell to", "Sektor sasaran anda"), perm: "owner", get: "/api/sectors", rows: ".", top: &[put(("Choose sectors", "Pilih sektor"), "/api/settings/target-sectors", "sectors:multi~{targets}>/api/sectors#packs@id,name")], subs: &[Sub { title: ("Sectors to choose from", "Sektor untuk dipilih"), rows: "packs", cols: "name sector", ..SUB }], ..SCREEN },
    Screen {
        id: "esg",
        group: 2,
        title: ("Energy and carbon", "Tenaga dan karbon"),
        perm: "owner",
        get: "/api/esg",
        rows: ".",
        top: &[
            post(("Add a reading", "Tambah bacaan"), "/api/esg", "month*~month kind*=electricity|water|diesel|petrol|waste label* qty* unit* factor"),
            file(("Export", "Eksport"), "/api/esg/export", "format:const~csv"),
        ],
        subs: &[Sub { title: ("Readings", "Bacaan"), rows: "entries", cols: "month kind label qty unit estimate_kg", actions: &[del(DELETE, "/api/esg/{id}").perm("owner")], ..SUB }],
        ..SCREEN
    },
    Screen {
        id: "discounts",
        group: 5,
        title: ("Discount limits", "Had diskaun"),
        perm: "owner",
        get: "/api/settings/discount-limits",
        cols: "name max_discount_pct",
        row: &[put(("Set limit", "Tetapkan had"), "/api/settings/discount-limits", "limits.id")],
        ..SCREEN
    },
    Screen {
        id: "approvals",
        group: 5,
        title: ("Approvals", "Kelulusan"),
        get: "/api/approvals/setup",
        rows: ".",
        top: &[post(("Hand over my approvals", "Serah kelulusan saya"), "/api/approval-delegations", "to_user*>/api/approvals/setup#people@id,name starts_on*:date~today ends_on*:date")],
        subs: &[
            Sub { title: ("Waiting to be signed", "Menunggu tandatangan"), rows: "pending", actions: &[post(("Sign off", "Tandatangan"), "/api/documents/{id}/signoff", "").confirm()], ..SUB },
            Sub { title: ("Handovers", "Penyerahan"), rows: "delegations", actions: &[del(DELETE, "/api/approval-delegations/{id}")], ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "automation",
        group: 5,
        title: ("Automatic rules", "Peraturan automatik"),
        perm: "owner",
        get: "/api/workflow",
        rows: ".",
        top: &[
            post(("Add a rule", "Tambah peraturan"), "/api/workflow/rules", "trigger*=invoice_overdue|order_done|large_order threshold action*=raise_priority|add_note|email_owner note"),
            post(("Check now", "Semak sekarang"), "/api/workflow/check", ""),
        ],
        subs: &[
            Sub { title: ("Rules", "Peraturan"), rows: "rules", actions: &[post(("On or off", "Buka atau tutup"), "/api/workflow/rules/{id}", "enabled:bool"), del(DELETE, "/api/workflow/rules/{id}")], ..SUB },
            Sub { title: ("Waiting for you", "Menunggu anda"), rows: "waiting", actions: &[post(("Approve or reject", "Lulus atau tolak"), "/api/workflow/runs/{id}", "approve:bool")], ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "branches",
        group: 3,
        title: ("Branches", "Cawangan"),
        perm: "manage_contacts",
        get: "/api/branches",
        rows: ".",
        top: &[post(("Add a branch", "Tambah cawangan"), "/api/branches", "name*").perm("owner")],
        subs: &[
            Sub { title: ("Branches", "Cawangan"), rows: "branches", actions: &[del(DELETE, "/api/branches/{id}").perm("owner")], ..SUB },
            Sub { title: ("Orders", "Pesanan"), rows: "jobs", actions: &[put(("Choose branch", "Pilih cawangan"), "/api/jobs/{id}/branch", "branch_id>/api/branches#branches@id,name")], ..SUB },
        ],
        ..SCREEN
    },
    Screen {
        id: "ai-setup",
        group: 4,
        title: ("AI settings", "Tetapan AI"),
        perm: "owner",
        get: "/api/settings/ai",
        rows: ".",
        top: &[
            post(("Change", "Tukar"), "/api/settings/ai", "mode*=off|guide|guide_data|rag provider:const~ilmu accept_disclosure:bool"),
            post(("Test it", "Uji"), "/api/settings/ai/test", ""),
        ],
        ..SCREEN
    },
    Screen {
        id: "pdf-report",
        group: 4,
        title: ("Report by email", "Laporan melalui e-mel"),
        perm: "owner",
        get: "/api/settings/pdf-report",
        rows: ".",
        top: &[
            put(("Change", "Tukar"), "/api/settings/pdf-report", "every*=off|weekly|monthly").edit(),
            file(("Download now", "Muat turun sekarang"), "/api/reports/owner.pdf", "every*=weekly|monthly~weekly"),
        ],
        ..SCREEN
    },
    Screen {
        id: "buyer-link",
        group: 4,
        title: ("Link for big buyers", "Pautan untuk pembeli besar"),
        perm: "owner",
        get: "/api/settings/buyer-link",
        rows: ".",
        top: &[
            post(("Make a new link", "Buat pautan baharu"), "/api/settings/buyer-link", ""),
            put(("About your business", "Tentang perniagaan anda"), "/api/settings/buyer-link/about", "about:long").edit(),
            del(("Switch the link off", "Tutup pautan"), "/api/settings/buyer-link"),
        ],
        ..SCREEN
    },
];

#[cfg(test)]
pub(crate) fn all_actions() -> Vec<&'static Action> {
    let mut out: Vec<&Action> = DOC_ACTIONS.iter().chain(LINE_ACTIONS).collect();
    for s in SCREENS {
        out.extend(s.row.iter().chain(s.top));
        out.extend(s.subs.iter().flat_map(|x| x.actions));
    }
    out.extend(DOC_SUBS.iter().flat_map(|x| x.actions));
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    /// (METHOD, path with every parameter written as {}) for every route decorator in src/api.
    fn python_routes() -> HashSet<(String, String)> {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../src/api");
        let mut out = HashSet::new();
        for f in std::fs::read_dir(dir).expect("src/api") {
            let src = std::fs::read_to_string(f.unwrap().path()).unwrap_or_default();
            let prefix = src.split_once("APIRouter(prefix=\"").and_then(|x| x.1.split_once('"')).map_or("", |x| x.0);
            for line in src.lines() {
                let Some(rest) = line.strip_prefix("@r.") else { continue };
                let Some((method, rest)) = rest.split_once("(\"") else { continue };
                let Some((path, _)) = rest.split_once('"') else { continue };
                out.insert((method.to_uppercase(), shape(&format!("{prefix}{path}"))));
            }
        }
        out
    }

    fn shape(path: &str) -> String {
        let path = path.split('?').next().unwrap();
        let seg: Vec<&str> = path.split('/').map(|s| if s.starts_with('{') { "{}" } else { s }).collect();
        seg.join("/")
    }

    #[test]
    fn every_path_exists_in_the_api() {
        let routes = python_routes();
        assert!(routes.len() > 100, "route scan found only {}", routes.len());
        let mut want: Vec<(String, &str)> = Vec::new();
        for a in all_actions() {
            let m = if a.method == "FILE" { "GET" } else { a.method };
            want.push((m.into(), a.path));
        }
        for s in SCREENS {
            want.push(("GET".into(), s.get));
            if !s.detail.is_empty() {
                want.push(("GET".into(), s.detail));
            }
        }
        for s in SCREENS.iter().flat_map(|s| s.subs).chain(DOC_SUBS) {
            if !s.get.is_empty() {
                want.push(("GET".into(), s.get));
            }
        }
        for src in field_specs().iter().flat_map(|f| crate::view::parse_fields(f)) {
            if !src.source.is_empty() {
                want.push(("GET".into(), src.source));
            }
        }
        // the ones written outside this table
        for (m, p) in [
            ("POST", "/api/login"),
            ("POST", "/api/import/contacts"),
            ("POST", "/api/logout"),
            ("GET", "/api/me"),
            ("GET", "/api/documents/{id}"),
            ("GET", "/api/documents/{id}/preview"),
        ] {
            want.push((m.into(), p));
        }
        let missing: Vec<_> = want.into_iter().filter(|(m, p)| !routes.contains(&(m.clone(), shape(p)))).collect();
        assert!(missing.is_empty(), "not in src/api: {missing:?}");
    }

    fn field_specs() -> Vec<&'static str> {
        all_actions().iter().map(|a| a.fields).chain(SCREENS.iter().map(|s| s.filters)).collect()
    }

    #[test]
    fn descriptions_are_consistent() {
        let mut ids = HashSet::new();
        for s in SCREENS {
            assert!(ids.insert(s.id), "duplicate screen {}", s.id);
            assert!(s.group < 6);
        }
        let cols = SCREENS.iter().map(|s| s.cols).chain(SCREENS.iter().flat_map(|s| s.subs).map(|s| s.cols));
        for c in cols.flat_map(str::split_whitespace) {
            // columns without a Malay word would show English in the Malay UI
            assert!(crate::i18n::known(c), "no label for column {c}");
        }
        for f in field_specs().iter().flat_map(|f| crate::view::parse_fields(f)) {
            if f.kind == "const" {
                assert!(!f.default.is_empty(), "const field {} needs a value", f.key);
            }
        }
    }
}
