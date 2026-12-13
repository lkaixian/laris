-- SYNTHETIC DEMO DATA, Johor only: a Pasir Gudang fabrication and signage shop getting ready to supply Singapore and JS-SEZ buyers.
-- Every company is invented; prices are placeholders. Creates a function only; nothing runs until seed_johor_demo(tenant) is called
-- (owner button "Load Johor demo", POST /api/suppliers-demo?set=johor). Uses seed_offer() from suppliers_seed.sql.
-- It plants a few awkward cases on purpose: cheapest below its minimum order, cheapest too slow, an expired quote, a delivery fee that flips the order,
-- a quantity tier that changes the winner, and a blocked supplier.
-- Twelve finished orders, their paperwork, and one SGD and one ringgit quote, so the readiness page has real numbers. Loads once, and only into a
-- business still named as a synthetic sample: it never writes into real books. Prices here are invented history, not the rules engine's.
CREATE OR REPLACE FUNCTION seed_johor_history(t uuid) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  u uuid; sg uuid; dc uuid; hw uuid; party uuid; dn uuid; enq uuid; q uuid; j uuid; pay uuid; i int; amt numeric(14,2); sent timestamptz; due date; lines jsonb;
  today date := (now() at time zone 'Asia/Kuala_Lumpur')::date;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM tenants WHERE id=t AND name LIKE 'SAMPLE %(synthetic)') THEN RETURN; END IF;
  IF EXISTS (SELECT 1 FROM documents WHERE tenant_id=t AND doc_no='DEMO-QT-SGD') THEN RETURN; END IF;
  SELECT id INTO u FROM users WHERE tenant_id=t AND role='owner' LIMIT 1;
  IF u IS NULL THEN RETURN; END IF;

  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES
    (t,'customer','SAMPLE Northbridge Facilities Pte Ltd (synthetic)','+60-000-4000001','1 Sample Way, Singapore') RETURNING id INTO sg;
  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES
    (t,'customer','SAMPLE Sedenak Data Hall Contractors Sdn Bhd (synthetic)','+60-000-4000002','Sedenak Tech Park, 81000 Kulai, Johor') RETURNING id INTO dc;
  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES
    (t,'customer','SAMPLE Senibong Marine Fittings (synthetic)','+60-000-4000003','Taman Senibong, 81750 Masai, Johor') RETURNING id INTO hw;

  FOR i IN 1..12 LOOP
    party := (ARRAY[sg, dc, hw])[1 + i % 3];
    amt := 800 + i * 175;
    sent := now() - make_interval(days => i * 6 + 10);
    due := (sent at time zone 'Asia/Kuala_Lumpur')::date + 10;
    INSERT INTO enquiries(tenant_id,party_id,channel,status,created_at) VALUES (t,party,'web','quoted',sent - make_interval(hours => 2 + i % 5)) RETURNING id INTO enq;
    INSERT INTO documents(tenant_id,direction,kind,party_id,doc_no,status,enquiry_id,approved_by,approved_at,sent_at,created_at)
      VALUES (t,'out','quotation',party,'DEMO-QT-'||lpad(i::text,2,'0'),'accepted',enq,u,sent,sent,sent) RETURNING id INTO q;
    INSERT INTO document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,price_override_reason)
      VALUES (q,1,'Fabricated brackets and site signage (synthetic)',1,'lot',amt,'owner_override','synthetic demo history');
    -- one order in twelve is late, so the on-time figure is a real one
    INSERT INTO jobs(tenant_id,quote_id,status,due_on,done_at,order_total,created_at)
      VALUES (t,q,'done',due,sent + make_interval(days => CASE WHEN i = 4 THEN 13 ELSE 9 END),amt,sent) RETURNING id INTO j;
    lines := jsonb_build_array(jsonb_build_object('no',1,'description','Fabricated brackets and site signage (synthetic)','qty','1','uom','lot',
                               'unit_price',amt::text,'discount_pct',null,'tax_rate',null,'is_header',false,'amount',amt::text));
    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,status,lines,subtotal,total,layout_snapshot,issued_by)
      VALUES (t,j,'delivery_order','DEMO-DO-'||i,'signed',lines,amt,amt,'{}',u) RETURNING id INTO dn;
    INSERT INTO delivery_signatures(tenant_id,deal_doc_id,signer_name,agreed,doc_sha256,signed_at)
      VALUES (t,dn,'Site receiver (synthetic)',true,'synthetic-demo',sent + make_interval(days => CASE WHEN i = 4 THEN 13 ELSE 9 END));
    CONTINUE WHEN i > 11;  -- the oldest is still missing its invoice and receipt (JS-INV-6 in seed_js_flow is the other unpaid one)
    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,lines,subtotal,total,extra,layout_snapshot,issued_by)
      VALUES (t,j,'invoice','DEMO-INV-'||i,lines,amt,amt,jsonb_build_object('deposit_paid','0','balance_due',amt::text),'{}',u);
    INSERT INTO payments(tenant_id,job_id,amount,method,paid_on,purpose,recorded_by,idempotency_key)
      VALUES (t,j,amt,'transfer',least(due + 3, today),'balance',u,'demo-payment-'||i) RETURNING id INTO pay;
    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,lines,subtotal,total,extra,layout_snapshot,issued_by,payment_id)
      VALUES (t,j,'receipt','DEMO-RC-'||i,lines,amt,amt,jsonb_build_object('balance','0'),'{}',u,pay);
  END LOOP;

  -- two quotes to act on: a ringgit draft, and an SGD quote already sent to the Singapore buyer (rate typed, synthetic)
  INSERT INTO documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until) VALUES (t,'out','quotation',dc,'DEMO-QT-MYR','draft',today + 30) RETURNING id INTO q;
  INSERT INTO document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,price_override_reason)
    VALUES (q,1,'Cable tray brackets, powder coated (synthetic)',200,'pc',14.50,'owner_override','synthetic demo history');
  INSERT INTO documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,approved_by,approved_at,sent_at,fx_currency,fx_rate,fx_on)
    VALUES (t,'out','quotation',sg,'DEMO-QT-SGD','sent',today + 30,u,now(),now(),'SGD',3.3,today) RETURNING id INTO q;
  INSERT INTO document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,price_override_reason)
    VALUES (q,1,'Wayfinding signage set, installed (synthetic)',1,'lot',4950,'owner_override','synthetic demo history');

  INSERT INTO waste_log(tenant_id,wasted_on,item,qty,uom,reason,created_by) VALUES
    (t,today - 12,'Acrylic offcuts (synthetic)',6.5,'kg','offcut',u), (t,today - 33,'Vinyl misprint (synthetic)',4,'m','error',u),
    (t,today - 51,'Aluminium offcuts (synthetic)',3.2,'kg','offcut',u);
  INSERT INTO esg_entries(tenant_id,month,kind,label,qty,unit,created_by)
    SELECT t,(date_trunc('month',today) - make_interval(months => m))::date,'electricity','Workshop meter (synthetic)',1850 - m * 60,'kWh',u FROM generate_series(1,3) m;

  INSERT INTO tenant_privacy(tenant_id,dpo_name,dpo_email) VALUES (t,'Demo data officer (synthetic)','privacy@example.invalid') ON CONFLICT (tenant_id) DO NOTHING;
  UPDATE tenants SET name='SAMPLE Pasir Gudang Fabrication and Signage (synthetic)', display_name=NULL,
    address='Jalan Sample 2, 81700 Pasir Gudang, Johor', ssm_no='SYNTHETIC-SSM', sst_registered=true, sst_no='SYNTHETIC-SST',
    einvoice_tin='SYNTHETIC001', einvoice_msic='18110', einvoice_state='01', einvoice_postcode='81700', einvoice_city='Pasir Gudang',
    quote_payment_terms='50% deposit, balance on delivery', fx_currency='SGD', fx_rate=3.3, fx_on=today,
    buyer_about='Metal brackets, acrylic and aluminium signage and light fabrication for factories and data-centre fit-outs in Johor. All data here is synthetic.'
    WHERE id=t;
END $$;

-- SYNTHETIC DEMO DATA: one Singapore buyer ordering from the Johor shop across the JS-SEZ border, seven orders each stopped at a different step,
-- so every screen from the inbox to the receipt has something to show: 1 enquiry on WhatsApp, 2 draft quote, 3 SGD quote sent, 4 accepted with
-- the deposit paid, 5 in production with the supplier's invoice for the materials, 6 delivered and invoiced (balance owed), 7 paid in full.
-- Loads once (doc JS-QT-07), only into the synthetic sample business. Prices are invented history, not the rules engine's.
CREATE OR REPLACE FUNCTION seed_js_flow(t uuid) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  u uuid; b uuid; sup uuid; enq uuid; q uuid; j uuid; pay uuid; i int; amt numeric(14,2); dep numeric(14,2); at timestamptz; lines jsonb;
  today date := (now() at time zone 'Asia/Kuala_Lumpur')::date;
  what text[] := ARRAY['Data hall wayfinding signs, 40 pcs','Rack labels and floor markers, 600 pcs','Illuminated acrylic lobby sign, 2.4 m',
                       'Cable tray brackets, powder coated, 300 pcs','Aluminium-framed safety sign boards, 24 pcs','Loading bay signage set, installed',
                       'Stainless steel nameplates for switch rooms, 80 pcs'];
  price numeric[] := ARRAY[3200,1850,6400,4350,5280,3900,2760];
  ago int[] := ARRAY[3,20,48,120,216,480,720];
  ask text[] := ARRAY['Hi, we are fitting out a data hall in Sedenak for a Singapore client. Need 40 wayfinding signs, can quote in SGD?',
                      'Need 600 rack labels + floor markers, same spec as last time. Price pls',
                      'Can you do an illuminated acrylic lobby sign 2.4 m wide? Drawing attached',
                      'Boss, 300 cable tray brackets powder coated grey, need in 3 weeks',
                      '24 safety sign boards with aluminium frame, for our Tuas plant',
                      'Loading bay signs supply and install, site in Kulai',
                      '80 stainless nameplates for switch rooms, engraved'];
BEGIN
  IF NOT EXISTS (SELECT 1 FROM tenants WHERE id=t AND name LIKE 'SAMPLE %(synthetic)') THEN RETURN; END IF;
  IF EXISTS (SELECT 1 FROM documents WHERE tenant_id=t AND doc_no='JS-QT-07') THEN RETURN; END IF;
  SELECT id INTO u FROM users WHERE tenant_id=t AND role='owner' LIMIT 1;
  IF u IS NULL THEN RETURN; END IF;
  SELECT id INTO sup FROM parties WHERE tenant_id=t AND role='supplier' AND name='SAMPLE Pasir Gudang Metal Works (synthetic)';
  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES
    (t,'customer','SAMPLE Tuas Data Centre Builders Pte Ltd (synthetic)','+60-000-4000010','2 Sample Link, Tuas, Singapore') RETURNING id INTO b;

  FOR i IN 1..7 LOOP
    at := now() - make_interval(hours => ago[i]);       -- older orders are further along
    amt := price[i];
    dep := round(amt / 2, 2);
    INSERT INTO enquiries(tenant_id,party_id,channel,status,created_at) VALUES (t,b,'whatsapp',CASE WHEN i <= 2 THEN 'new' ELSE 'quoted' END,at) RETURNING id INTO enq;
    INSERT INTO messages(enquiry_id,direction,channel,body,created_at) VALUES (enq,'in','whatsapp',ask[i],at);
    CONTINUE WHEN i = 1;                                  -- 1: only the enquiry, waiting in the inbox

    INSERT INTO documents(tenant_id,direction,kind,party_id,doc_no,status,enquiry_id,valid_until,deposit_pct,payment_terms,lead_time_days,customer_ref,
                          approved_by,approved_at,sent_at,fx_currency,fx_rate,fx_on,created_at)
      VALUES (t,'out','quotation',b,'JS-QT-'||lpad(i::text,2,'0'),
              (CASE WHEN i = 2 THEN 'draft' WHEN i = 3 THEN 'sent' ELSE 'accepted' END)::doc_status,enq,(at at time zone 'Asia/Kuala_Lumpur')::date + 30,
              50,'50% deposit, balance on delivery',14,'SAMPLE-PO-'||(4400+i),
              CASE WHEN i > 2 THEN u END,CASE WHEN i > 2 THEN at + interval '40 minutes' END,CASE WHEN i > 2 THEN at + interval '45 minutes' END,
              'SGD',3.3,(at at time zone 'Asia/Kuala_Lumpur')::date,at + interval '30 minutes') RETURNING id INTO q;
    INSERT INTO document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,price_override_reason)
      VALUES (q,1,what[i]||' (synthetic)',1,'lot',amt,'owner_override','synthetic demo history');
    IF i > 2 THEN INSERT INTO messages(enquiry_id,document_id,direction,channel,body,created_at)
      VALUES (enq,q,'out','whatsapp','Quotation JS-QT-'||lpad(i::text,2,'0')||' attached, valid 30 days. 50% deposit to confirm.',at + interval '45 minutes'); END IF;
    CONTINUE WHEN i <= 3;                                 -- 2: draft to approve; 3: sent, waiting for the buyer

    lines := jsonb_build_array(jsonb_build_object('no',1,'description',what[i]||' (synthetic)','qty','1','uom','lot',
                               'unit_price',amt::text,'discount_pct',null,'tax_rate',null,'is_header',false,'amount',amt::text));
    INSERT INTO jobs(tenant_id,quote_id,status,due_on,started_at,done_at,order_total,created_at,created_by)
      VALUES (t,q,(CASE WHEN i = 4 THEN 'todo' WHEN i = 5 THEN 'doing' ELSE 'done' END),(at at time zone 'Asia/Kuala_Lumpur')::date + 15,
              CASE WHEN i >= 5 THEN at + interval '3 days' END,CASE WHEN i >= 6 THEN at + interval '12 days' END,amt,at + interval '1 day',u) RETURNING id INTO j;
    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,lines,subtotal,total,extra,layout_snapshot,issued_by,issued_at)
      VALUES (t,j,'proforma','JS-PF-'||i,lines,amt,amt,jsonb_build_object('deposit_pct','50','deposit_amount',dep::text),'{}',u,at + interval '1 day');
    INSERT INTO payments(tenant_id,job_id,amount,method,reference,paid_on,purpose,recorded_by,idempotency_key)
      VALUES (t,j,dep,'transfer','SAMPLE-TT-'||i,(at at time zone 'Asia/Kuala_Lumpur')::date + 2,'deposit',u,'js-flow-deposit-'||i);
    CONTINUE WHEN i = 4;                                  -- 4: accepted, deposit in, waiting to start

    IF sup IS NOT NULL THEN                               -- the materials bought from a Johor supplier for this order
      INSERT INTO documents(tenant_id,direction,kind,party_id,doc_no,status,issued_on,created_at)
        VALUES (t,'in','invoice',sup,'SAMPLE-PGMW-'||(900+i),'accepted',(at at time zone 'Asia/Kuala_Lumpur')::date + 3,at + interval '3 days') RETURNING id INTO q;
      INSERT INTO document_lines(document_id,line_no,description,qty,uom,unit_price)
        VALUES (q,1,'Aluminium frame profile 3 m (synthetic)',12,'pc',34);
    END IF;
    CONTINUE WHEN i = 5;                                  -- 5: in the workshop

    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,status,lines,subtotal,total,layout_snapshot,issued_by,issued_at)
      VALUES (t,j,'delivery_order','JS-DO-'||i,'signed',lines,amt,amt,'{}',u,at + interval '12 days') RETURNING id INTO q;
    INSERT INTO delivery_signatures(tenant_id,deal_doc_id,signer_name,agreed,doc_sha256,signed_at)
      VALUES (t,q,'Site receiver, Sedenak (synthetic)',true,'synthetic-demo',at + interval '12 days');
    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,lines,subtotal,total,extra,layout_snapshot,issued_by,issued_at)
      VALUES (t,j,'invoice','JS-INV-'||i,lines,amt,amt,jsonb_build_object('deposit_paid',dep::text,'balance_due',(amt-dep)::text),'{}',u,at + interval '12 days');
    CONTINUE WHEN i = 6;                                  -- 6: delivered and invoiced, balance still owed

    INSERT INTO payments(tenant_id,job_id,amount,method,reference,paid_on,purpose,recorded_by,idempotency_key)
      VALUES (t,j,amt-dep,'transfer','SAMPLE-TT-'||i||'B',least((at at time zone 'Asia/Kuala_Lumpur')::date + 20,today),'balance',u,'js-flow-balance-'||i) RETURNING id INTO pay;
    INSERT INTO deal_docs(tenant_id,job_id,kind,doc_no,lines,subtotal,total,extra,layout_snapshot,issued_by,payment_id,issued_at)
      VALUES (t,j,'receipt','JS-RC-'||i,lines,amt,amt,jsonb_build_object('balance','0'),'{}',u,pay,least(at + interval '20 days',now()));
  END LOOP;
END $$;

CREATE OR REPLACE FUNCTION seed_johor_demo(t uuid) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  s1 uuid; s2 uuid; s3 uuid; s4 uuid; s5 uuid; s6 uuid; s7 uuid;
  acr uuid; vin uuid; led uuid; alu uuid; ban uuid;
BEGIN
  PERFORM seed_johor_history(t);
  IF EXISTS (SELECT 1 FROM products WHERE tenant_id=t) THEN PERFORM seed_js_flow(t); RETURN; END IF;
  INSERT INTO supplier_settings(tenant_id) VALUES (t) ON CONFLICT DO NOTHING;

  INSERT INTO products(tenant_id,name,base_uom,category,item_key) VALUES (t,'Acrylic sheet 3mm (1.22 x 2.44 m)','pc','signage materials','acrylic_3mm_sheet') RETURNING id INTO acr;
  INSERT INTO products(tenant_id,name,base_uom,category,item_key) VALUES (t,'Self-adhesive vinyl roll 1.22 m','m','signage materials','vinyl_roll') RETURNING id INTO vin;
  INSERT INTO products(tenant_id,name,base_uom,category,item_key) VALUES (t,'LED module strip, white (pack)','pc','lighting','led_module') RETURNING id INTO led;
  INSERT INTO products(tenant_id,name,base_uom,category,item_key) VALUES (t,'Aluminium frame profile 3 m','pc','frames','alu_frame_3m') RETURNING id INTO alu;
  INSERT INTO products(tenant_id,name,base_uom,category,item_key) VALUES (t,'PVC banner roll 3.2 m','m','printing media','pvc_banner') RETURNING id INTO ban;
  INSERT INTO product_aliases(tenant_id,product_id,lang,alias) VALUES
    (t,acr,'en','acrylic sheet'),(t,acr,'ms','kepingan akrilik'),(t,acr,'zh','亚克力板'),
    (t,vin,'en','vinyl'),(t,vin,'ms','vinil'),(t,vin,'zh','乙烯基贴纸'),
    (t,led,'en','led module'),(t,led,'ms','modul led'),(t,led,'zh','LED模组'),
    (t,alu,'en','aluminium frame'),(t,alu,'ms','bingkai aluminium'),(t,alu,'zh','铝框'),
    (t,ban,'en','pvc banner'),(t,ban,'ms','kain sepanduk'),(t,ban,'zh','PVC横幅布');

  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Larkin Acrylic Supplies Sdn Bhd (synthetic)','+60-000-2000001') RETURNING id INTO s1;
  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Skudai Signage Materials (synthetic)','+60-000-2000002') RETURNING id INTO s2;
  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Pasir Gudang Metal Works (synthetic)','+60-000-2000003') RETURNING id INTO s3;
  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Senai Print Media Sdn Bhd (synthetic)','+60-000-2000004') RETURNING id INTO s4;
  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Muar Lighting Trading (synthetic)','+60-000-2000005') RETURNING id INTO s5;
  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Batu Pahat Plastics (synthetic)','+60-000-2000006') RETURNING id INTO s6;
  INSERT INTO parties(tenant_id,role,name,contact) VALUES (t,'supplier','SAMPLE Kulai Cheap Sheets (synthetic)','+60-000-2000007') RETURNING id INTO s7;

  INSERT INTO supplier_profiles(supplier_id,tenant_id,state,categories,certs,payment_days,standing,on_time_pct,price_stability_pct,response_hours,distance_km,last_order_on) VALUES
    (s1,t,'Johor','{signage materials}','{sst,einvoice}',30,'preferred',96,92,2,8,(now() at time zone 'Asia/Kuala_Lumpur')::date-4),
    (s2,t,'Johor','{signage materials,printing media}','{sst}',30,'normal',91,90,3,18,(now() at time zone 'Asia/Kuala_Lumpur')::date-15),
    (s3,t,'Johor','{frames}','{sst,einvoice}',30,'normal',88,87,6,35,(now() at time zone 'Asia/Kuala_Lumpur')::date-35),
    (s4,t,'Johor','{printing media,signage materials}','{sst}',14,'normal',93,94,3,28,(now() at time zone 'Asia/Kuala_Lumpur')::date-9),
    (s5,t,'Johor','{lighting}','{sst}',45,'normal',84,82,9,170,(now() at time zone 'Asia/Kuala_Lumpur')::date-50),
    (s6,t,'Johor','{signage materials,frames}','{}',30,'normal',80,78,12,110,NULL),
    (s7,t,'Johor','{signage materials}','{}',0,'blocked',58,45,48,30,NULL);

  -- Acrylic sheet
  PERFORM seed_offer(t,s1,acr,'sheet',1,'[{"min_packs":"1","price":"118"},{"min_packs":"20","price":"109"}]',NULL,2,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+30,NULL,30);  -- the preferred supplier; tier at 20
  PERFORM seed_offer(t,s2,acr,'sheet',1,'[{"min_packs":"1","price":"112"}]',10,3,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+30,NULL,30);                                        -- cheaper, but minimum 10 sheets
  PERFORM seed_offer(t,s4,acr,'sheet',1,'[{"min_packs":"1","price":"115"}]',NULL,2,35,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+30,NULL,14);                                    -- delivery fee flips the order for small buys
  PERFORM seed_offer(t,s6,acr,'sheet',1,'[{"min_packs":"1","price":"108"}]',NULL,8,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+30,NULL,30);                                     -- cheapest, but 8 days
  PERFORM seed_offer(t,s7,acr,'sheet',1,'[{"min_packs":"1","price":"99"}]',NULL,1,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+30,NULL,0);                                       -- blocked supplier
  -- Vinyl roll
  PERFORM seed_offer(t,s2,vin,'roll of 50 m',50,'[{"min_packs":"1","price":"380"}]',NULL,2,20,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+25,NULL,30);
  PERFORM seed_offer(t,s4,vin,'roll of 50 m',50,'[{"min_packs":"1","price":"365"},{"min_packs":"5","price":"345"}]',NULL,2,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+25,NULL,14);
  PERFORM seed_offer(t,s1,vin,'roll of 50 m',50,'[{"min_packs":"1","price":"372"}]',NULL,3,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date-2,NULL,30);                               -- expired quote
  -- LED modules
  PERFORM seed_offer(t,s5,led,'pack of 20',20,'[{"min_packs":"1","price":"46"}]',NULL,3,25,300,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+20,NULL,45);
  PERFORM seed_offer(t,s2,led,'pack of 20',20,'[{"min_packs":"1","price":"52"}]',NULL,2,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+20,NULL,30);
  -- Aluminium frame
  PERFORM seed_offer(t,s3,alu,'length',1,'[{"min_packs":"1","price":"34"},{"min_packs":"30","price":"30"}]',NULL,3,30,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+20,NULL,30);
  PERFORM seed_offer(t,s6,alu,'length',1,'[{"min_packs":"1","price":"35"}]',NULL,4,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+20,NULL,30);
  -- PVC banner roll
  PERFORM seed_offer(t,s4,ban,'roll of 50 m',50,'[{"min_packs":"1","price":"310"}]',NULL,2,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+25,NULL,14);
  PERFORM seed_offer(t,s2,ban,'roll of 50 m',50,'[{"min_packs":"1","price":"325"}]',NULL,3,0,NULL,0,(now() at time zone 'Asia/Kuala_Lumpur')::date+25,NULL,30);

  -- Customers: Johor businesses that order signs
  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES
    (t,'customer','SAMPLE Kopitiam Taman Molek, Johor Bahru (synthetic)','+60-000-3000001','Taman Molek, 81100 Johor Bahru, Johor'),
    (t,'customer','SAMPLE Klinik Mutiara Skudai (synthetic)','+60-000-3000002','Taman Universiti, 81300 Skudai, Johor'),
    (t,'customer','SAMPLE Sekolah Bimbingan Muar (synthetic)','+60-000-3000003','Jalan Abdullah, 84000 Muar, Johor'),
    (t,'customer','SAMPLE Pasir Gudang Hardware (synthetic)','+60-000-3000004','Bandar Seri Alam, 81750 Masai, Johor'),
    (t,'customer','SAMPLE Iskandar Puteri Showroom (synthetic)','+60-000-3000005','Medini, 79200 Iskandar Puteri, Johor'),
    (t,'customer','SAMPLE Batu Pahat Bakery (synthetic)','+60-000-3000006','Jalan Rahmat, 83000 Batu Pahat, Johor')
  ON CONFLICT DO NOTHING;
  PERFORM seed_js_flow(t);
END $$;

-- SYNTHETIC DEMO DATA: a cohort of ten invented Johor SMEs with twelve weeks of readiness snapshots, so the partner dashboard has a story to show.
-- Nothing here is a real business or a real figure. Every tenant is named "SAMPLE ... (synthetic)" and the cohort is flagged synthetic, which the
-- partner screen and the PDF both print. Called only by the platform admin (POST /api/admin/cohorts/demo); returns the join code's cohort id.
-- Scores climb because each check turns ok at a fixed week per business (a deterministic pattern, no random numbers); the figures are made up.
CREATE OR REPLACE FUNCTION seed_johor_cohort(p_partner text, p_name text, p_template text, p_margin numeric) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  o text := coalesce(current_setting('laris.tenant', true), '');
  keys text[] := ARRAY['sst','einvoice','quote_speed','on_time','chain','terms','pdpa','waste','sgd'];
  dist text[] := ARRAY['johor_bahru','kulai','pontian','kota_tinggi','batu_pahat','muar','johor_bahru','kulai','muar','other'];
  mon date := date_trunc('week', (now() at time zone 'Asia/Kuala_Lumpur'))::date;
  org uuid; coh uuid; t uuid; i int; w int; j int; done int; chk jsonb;
BEGIN
  PERFORM set_config('laris.tenant', '*', true);
  SELECT id INTO org FROM partner_orgs WHERE lower(name) = lower(p_partner);
  IF org IS NULL THEN INSERT INTO partner_orgs(name) VALUES (p_partner) RETURNING id INTO org; END IF;
  SELECT id INTO coh FROM cohorts WHERE org_id = org AND lower(name) = lower(p_name);
  IF coh IS NOT NULL THEN PERFORM set_config('laris.tenant', o, true); RETURN coh; END IF;  -- loads once
  INSERT INTO cohorts(org_id, name, synthetic) VALUES (org, p_name, true) RETURNING id INTO coh;
  FOR i IN 1..10 LOOP
    INSERT INTO tenants(name, display_name, trade_template, currency, min_margin_pct)
      VALUES ('SAMPLE Johor SME ' || i || ' (synthetic)', 'SAMPLE Johor SME ' || i || ' (synthetic)', p_template, 'MYR', p_margin) RETURNING id INTO t;
    INSERT INTO cohort_members(cohort_id, tenant_id, district, show_name, consent_version, consented_at, joined_on)
      VALUES (coh, t, dist[i], i <= 4, 'synthetic', (mon - 77)::timestamptz, mon - 77);
    FOR w IN 0..11 LOOP
      chk := '{}'::jsonb; done := 0;
      FOR j IN 1..9 LOOP
        IF ((i * 5 + j * 7) % 13) <= w THEN chk := chk || jsonb_build_object(keys[j], 'ok'); done := done + 1;
        ELSE chk := chk || jsonb_build_object(keys[j], 'todo'); END IF;
      END LOOP;
      INSERT INTO readiness_snapshots(tenant_id, week_of, taken_on, score, done, total, checks, median_quote_minutes, on_time_pct, chain_pct)
        VALUES (t, mon - 77 + 7 * w, mon - 77 + 7 * w, round(100.0 * done / 9), done, 9, chk,
                greatest(30, 620 - w * 40 - i * 12), least(100, 58 + w * 3 + i), least(100, 50 + w * 4 + i));
    END LOOP;
  END LOOP;
  PERFORM set_config('laris.tenant', o, true);
  RETURN coh;
END $$;

-- SYNTHETIC DEMO DATA, buying from overseas: a China supplier (Shenzhen, CNY, FOB Shenzhen) and a Singapore supplier (SGD, DAP Johor Bahru), one foreign purchase order each,
-- four invented shipping companies with quotes, and six shipments recorded for one of them. Only into a business still named as a synthetic sample, loads once, and is called only
-- when the cross-border switches are on (POST /api/suppliers-demo?set=johor). No duty, tax or freight rate is invented: the import file stays empty for the owner to type, and the one
-- exchange rate on the shipping request is labelled synthetic. The six shipments sit in ONE business, so the directory still says "Not enough history" (it needs 3 different businesses).
CREATE OR REPLACE FUNCTION seed_crossborder_demo(t uuid, with_shipping boolean) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  u uuid; cn uuid; sgp uuid; po_cn uuid; po_sg uuid; req uuid; tg uuid; i int; names text[] := ARRAY['A','B','C','D']; cid uuid; co uuid[] := '{}';
  prices numeric[] := ARRAY[1180, 1450, 990, 1320]; cur text[] := ARRAY['MYR','CNY','MYR','MYR']; days int[] := ARRAY[18, 12, NULL, 24];
  today date := (now() at time zone 'Asia/Kuala_Lumpur')::date; prev text := coalesce(current_setting('laris.tenant', true), '');
BEGIN
  IF NOT EXISTS (SELECT 1 FROM tenants WHERE id=t AND name LIKE 'SAMPLE %(synthetic)') THEN RETURN; END IF;
  IF EXISTS (SELECT 1 FROM parties WHERE tenant_id=t AND name='SAMPLE Shenzhen Brightlight Co (synthetic)') THEN RETURN; END IF;
  SELECT id INTO u FROM users WHERE tenant_id=t AND role='owner' LIMIT 1;
  IF u IS NULL THEN RETURN; END IF;
  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES (t,'supplier','SAMPLE Shenzhen Brightlight Co (synthetic)','+60-000-5000001','1 Sample Road, Shenzhen, China') RETURNING id INTO cn;
  INSERT INTO supplier_profiles(supplier_id,tenant_id,country,currency,foreign_tax_id,default_incoterm,loading_place,languages,contact_channel)
    VALUES (cn,t,'CN','CNY','SYNTHETIC-CN-0001','FOB','Shenzhen',ARRAY['zh','en'],'wechat');
  INSERT INTO parties(tenant_id,role,name,contact,address) VALUES (t,'supplier','SAMPLE Tuas Precision Pte Ltd (synthetic)','+60-000-5000002','2 Sample Link, Tuas, Singapore') RETURNING id INTO sgp;
  INSERT INTO supplier_profiles(supplier_id,tenant_id,country,currency,foreign_tax_id,default_incoterm,loading_place,languages,contact_channel)
    VALUES (sgp,t,'SG','SGD','SYNTHETIC-SG-0001','DAP','Johor Bahru',ARRAY['en'],'email');
  INSERT INTO chain_docs(tenant_id,kind,doc_no,status,deal_id,party_id,lines,subtotal,total,currency,incoterm,incoterm_place,created_by) VALUES
    (t,'spo','XB-PO-CN-1','draft',gen_random_uuid(),cn,jsonb_build_array(jsonb_build_object('no',1,'description','LED strip, 5 m reels (synthetic)','qty','400','uom','reel','unit_price','2.50','line_total','1000.00')),1000,1000,'CNY','FOB','Shenzhen',u) RETURNING id INTO po_cn;
  INSERT INTO chain_docs(tenant_id,kind,doc_no,status,deal_id,party_id,lines,subtotal,total,currency,incoterm,incoterm_place,created_by) VALUES
    (t,'spo','XB-PO-SG-1','draft',gen_random_uuid(),sgp,jsonb_build_array(jsonb_build_object('no',1,'description','Precision brackets (synthetic)','qty','200','uom','pc','unit_price','6.00','line_total','1200.00')),1200,1200,'SGD','DAP','Johor Bahru',u) RETURNING id INTO po_sg;
  IF NOT with_shipping THEN RETURN; END IF;

  PERFORM set_config('laris.tenant','*',true);   -- the directory belongs to no business
  FOR i IN 1..4 LOOP
    SELECT id INTO cid FROM shipping_companies WHERE name='SAMPLE Freight '||names[i] AND synthetic;
    IF cid IS NULL THEN
      INSERT INTO shipping_companies(name,country,services,lanes,handles,contact_email,website,synthetic,status)
        VALUES ('SAMPLE Freight '||names[i],'CN',ARRAY['sea_lcl'],ARRAY['Shenzhen to Pasir Gudang'],'Synthetic demo company: not real.','ops'||lower(names[i])||'@example.invalid','https://example.invalid','t','active') RETURNING id INTO cid;
    END IF;
    co := co || cid;
  END LOOP;
  PERFORM set_config('laris.tenant', t::text, true);
  INSERT INTO shipping_requests(tenant_id,po_id,service,origin,destination,incoterm,weight_kg,cbm,packages,goods_description,dangerous_goods,ready_on,needs_clearance,fx,created_by)
    VALUES (t,po_cn,'sea_lcl','Shenzhen','Pasir Gudang','FOB',420,3.5,12,'LED strip lights',false,today+10,true,
            jsonb_build_object('CNY',jsonb_build_object('rate','0.62','on',today::text,'source','synthetic demo rate: type your own')),u) RETURNING id INTO req;
  FOR i IN 1..4 LOOP
    INSERT INTO shipping_request_targets(tenant_id,request_id,company_id,company_name,token_hash,expires_at,mailed_at)
      VALUES (t,req,co[i],'SAMPLE Freight '||names[i],encode(sha256(gen_random_uuid()::text::bytea),'hex'),now()+interval '14 days',now()) RETURNING id INTO tg;
    INSERT INTO shipping_quotes(tenant_id,request_id,target_id,price,currency,inclusions,transit_days,valid_until,notes)
      VALUES (t,req,tg,prices[i],cur[i],'Port to port; clearance not included (synthetic)',days[i],today+30,'Synthetic demo quote');
  END LOOP;
  PERFORM set_config('laris.tenant', t::text, true);
  FOR i IN 1..6 LOOP   -- six finished shipments with company A: five on time, one late
    INSERT INTO shipping_requests(tenant_id,po_id,service,origin,destination,weight_kg,cbm,packages,goods_description,ready_on)
      VALUES (t,po_cn,'sea_lcl','Shenzhen','Pasir Gudang',100,1,4,'Earlier synthetic order',today-60-i*10) RETURNING id INTO req;
    INSERT INTO shipments(tenant_id,request_id,company_id,service,quoted_transit_days,ship_on,delivered_on,total_paid,paid_currency,problems,extra_charges,outcome_at)
      VALUES (t,req,co[1],'sea_lcl',18,today-50-i*10,today-50-i*10+CASE WHEN i=6 THEN 25 ELSE 16 END,1180,'MYR',CASE WHEN i=6 THEN ARRAY['late'] ELSE '{}' END,false,now());
  END LOOP;
  PERFORM set_config('laris.tenant', prev, true);
END $$;
