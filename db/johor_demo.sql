-- SYNTHETIC DEMO DATA, Johor only: the suppliers and customers a Johor signage shop would really deal with (for the Johor visitor-services demo).
-- Every company is invented; prices are placeholders. Creates a function only; nothing runs until seed_johor_demo(tenant) is called
-- (owner button "Load Johor demo", POST /api/suppliers-demo?set=johor). Uses seed_offer() from suppliers_seed.sql.
-- It plants a few awkward cases on purpose: cheapest below its minimum order, cheapest too slow, an expired quote, a delivery fee that flips the order,
-- a quantity tier that changes the winner, and a blocked supplier.
CREATE OR REPLACE FUNCTION seed_johor_demo(t uuid) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  s1 uuid; s2 uuid; s3 uuid; s4 uuid; s5 uuid; s6 uuid; s7 uuid;
  acr uuid; vin uuid; led uuid; alu uuid; ban uuid;
BEGIN
  IF EXISTS (SELECT 1 FROM products WHERE tenant_id=t) THEN RETURN; END IF;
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
END $$;
