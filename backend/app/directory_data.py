"""Built-in company directory (IT and non-IT, large and small). Format per line:
Name | aliases (comma separated) | IT or Non-IT | industry | headquarters | size band | website
Size is only given where it is well known. Other companies can be found live from Wikidata or added by users."""

RAW = """
Tata Consultancy Services|TCS,Tata Consultancy|IT|IT Services & Consulting|Mumbai|10,000+|https://www.tcs.com
Infosys|Infosys Limited,INFY|IT|IT Services & Consulting|Bengaluru|10,000+|https://www.infosys.com
Wipro|Wipro Limited|IT|IT Services & Consulting|Bengaluru|10,000+|https://www.wipro.com
HCLTech|HCL Technologies,HCL Tech,HCL|IT|IT Services & Consulting|Noida|10,000+|https://www.hcltech.com
Tech Mahindra|TechM|IT|IT Services & Consulting|Pune|10,000+|https://www.techmahindra.com
LTIMindtree|LTI Mindtree,Mindtree,L&T Infotech,LTI|IT|IT Services & Consulting|Mumbai|10,000+|https://www.ltimindtree.com
Mphasis||IT|IT Services & Consulting|Bengaluru||https://www.mphasis.com
Persistent Systems|Persistent|IT|IT Services & Consulting|Pune||https://www.persistent.com
Coforge|NIIT Technologies|IT|IT Services & Consulting|Noida||https://www.coforge.com
Cyient|Infotech Enterprises|IT|IT Services & Consulting|Hyderabad||https://www.cyient.com
Zensar Technologies|Zensar|IT|IT Services & Consulting|Pune||https://www.zensar.com
Hexaware Technologies|Hexaware|IT|IT Services & Consulting|Mumbai||https://hexaware.com
Birlasoft||IT|IT Services & Consulting|Noida||https://www.birlasoft.com
Sonata Software|Sonata|IT|IT Services & Consulting|Bengaluru||https://www.sonata-software.com
Mastek||IT|IT Services & Consulting|Mumbai||https://www.mastek.com
KPIT Technologies|KPIT|IT|IT Services & Consulting|Pune||https://www.kpit.com
Tata Elxsi|Elxsi|IT|IT Services & Consulting|Bengaluru||https://www.tataelxsi.com
L&T Technology Services|LTTS|IT|IT Services & Consulting|Mumbai||https://www.ltts.com
Happiest Minds Technologies|Happiest Minds|IT|IT Services & Consulting|Bengaluru||https://www.happiestminds.com
Firstsource Solutions|Firstsource|IT|BPO & IT-enabled Services|Mumbai||https://www.firstsource.com
Genpact||IT|BPO & IT-enabled Services|New York||https://www.genpact.com
WNS Global Services|WNS|IT|BPO & IT-enabled Services|Mumbai||https://www.wns.com
EXL Service|EXL|IT|BPO & IT-enabled Services|New York||https://www.exlservice.com
Sutherland Global|Sutherland|IT|BPO & IT-enabled Services|Rochester||https://www.sutherlandglobal.com
Concentrix||IT|BPO & IT-enabled Services|Newark||https://www.concentrix.com
Teleperformance||IT|BPO & IT-enabled Services|Paris||https://www.teleperformance.com
Nagarro||IT|IT Services & Consulting|Munich||https://www.nagarro.com
EPAM Systems|EPAM|IT|IT Services & Consulting|Newtown||https://www.epam.com
Thoughtworks||IT|IT Services & Consulting|Chicago||https://www.thoughtworks.com
Publicis Sapient|Sapient|IT|IT Services & Consulting|Boston||https://www.publicissapient.com
Accenture||IT|IT Services & Consulting|Dublin|10,000+|https://www.accenture.com
Capgemini||IT|IT Services & Consulting|Paris|10,000+|https://www.capgemini.com
Cognizant|CTS,Cognizant Technology Solutions|IT|IT Services & Consulting|Teaneck|10,000+|https://www.cognizant.com
IBM|International Business Machines|IT|IT Services & Consulting|Armonk|10,000+|https://www.ibm.com
DXC Technology|DXC|IT|IT Services & Consulting|Ashburn||https://dxc.com
NTT DATA|NTT Data|IT|IT Services & Consulting|Tokyo||https://www.nttdata.com
Fujitsu||IT|IT Services & Consulting|Tokyo||https://www.fujitsu.com
Tata Communications||IT|Telecom & Network Services|Mumbai||https://www.tatacommunications.com
Virtusa||IT|IT Services & Consulting|Westborough||https://www.virtusa.com
Hitachi Digital|Hitachi Vantara,Hitachi|IT|IT Services & Consulting|Tokyo||https://www.hitachi.com
Kyndryl||IT|IT Services & Consulting|New York||https://www.kyndryl.com
Google|Alphabet,Google India|IT|Software Product|Mountain View|10,000+|https://www.google.com
Microsoft|Microsoft India|IT|Software Product|Redmond|10,000+|https://www.microsoft.com
Amazon|Amazon India,AWS,Amazon Web Services|IT|Internet & E-commerce|Seattle|10,000+|https://www.amazon.com
Apple||IT|Semiconductors & Hardware|Cupertino|10,000+|https://www.apple.com
Meta|Facebook,Instagram,WhatsApp|IT|Internet & E-commerce|Menlo Park|10,000+|https://about.meta.com
Netflix||IT|Media & Entertainment|Los Gatos||https://www.netflix.com
Adobe||IT|Software Product|San Jose||https://www.adobe.com
Oracle||IT|Software Product|Austin|10,000+|https://www.oracle.com
SAP||IT|Software Product|Walldorf|10,000+|https://www.sap.com
Salesforce||IT|Software Product|San Francisco||https://www.salesforce.com
Intel||IT|Semiconductors & Hardware|Santa Clara|10,000+|https://www.intel.com
NVIDIA|Nvidia|IT|Semiconductors & Hardware|Santa Clara||https://www.nvidia.com
AMD|Advanced Micro Devices|IT|Semiconductors & Hardware|Santa Clara||https://www.amd.com
Qualcomm||IT|Semiconductors & Hardware|San Diego||https://www.qualcomm.com
Texas Instruments|TI|IT|Semiconductors & Hardware|Dallas||https://www.ti.com
Micron Technology|Micron|IT|Semiconductors & Hardware|Boise||https://www.micron.com
Cisco|Cisco Systems|IT|Semiconductors & Hardware|San Jose||https://www.cisco.com
VMware||IT|Software Product|Palo Alto||https://www.vmware.com
Dell Technologies|Dell|IT|Semiconductors & Hardware|Round Rock||https://www.dell.com
HP|Hewlett-Packard,HP Inc|IT|Semiconductors & Hardware|Palo Alto||https://www.hp.com
Hewlett Packard Enterprise|HPE|IT|Semiconductors & Hardware|Houston||https://www.hpe.com
Samsung|Samsung Electronics,Samsung India|IT|Semiconductors & Hardware|Suwon|10,000+|https://www.samsung.com
Sony||IT|Semiconductors & Hardware|Tokyo||https://www.sony.com
LG Electronics|LG|Non-IT|Consumer Durables|Seoul||https://www.lg.com
Uber||IT|Internet & E-commerce|San Francisco||https://www.uber.com
Airbnb||IT|Internet & E-commerce|San Francisco||https://www.airbnb.com
LinkedIn||IT|Internet & E-commerce|Sunnyvale||https://www.linkedin.com
Atlassian||IT|Software Product|Sydney||https://www.atlassian.com
Intuit||IT|Software Product|Mountain View||https://www.intuit.com
Walmart Global Tech|Walmart Labs|IT|Internet & E-commerce|Bentonville||https://tech.walmart.com
PayPal||IT|Fintech|San Jose||https://www.paypal.com
Visa||IT|Fintech|San Francisco||https://www.visa.com
Mastercard||IT|Fintech|Purchase||https://www.mastercard.com
American Express|Amex|Non-IT|Banking & Financial Services|New York||https://www.americanexpress.com
Goldman Sachs||Non-IT|Banking & Financial Services|New York||https://www.goldmansachs.com
JPMorgan Chase|JP Morgan,JPMC|Non-IT|Banking & Financial Services|New York||https://www.jpmorganchase.com
Morgan Stanley||Non-IT|Banking & Financial Services|New York||https://www.morganstanley.com
Citi|Citibank,Citigroup|Non-IT|Banking & Financial Services|New York||https://www.citigroup.com
Barclays||Non-IT|Banking & Financial Services|London||https://www.barclays.com
Deutsche Bank||Non-IT|Banking & Financial Services|Frankfurt||https://www.db.com
Wells Fargo||Non-IT|Banking & Financial Services|San Francisco||https://www.wellsfargo.com
Standard Chartered||Non-IT|Banking & Financial Services|London||https://www.sc.com
HSBC||Non-IT|Banking & Financial Services|London||https://www.hsbc.com
Flipkart||IT|Internet & E-commerce|Bengaluru||https://www.flipkart.com
Swiggy||IT|Internet & E-commerce|Bengaluru||https://www.swiggy.com
Zomato|Eternal|IT|Internet & E-commerce|Gurugram||https://www.zomato.com
Paytm|One97 Communications|IT|Fintech|Noida||https://paytm.com
PhonePe||IT|Fintech|Bengaluru||https://www.phonepe.com
Razorpay||IT|Fintech|Bengaluru||https://razorpay.com
Zerodha||IT|Fintech|Bengaluru||https://zerodha.com
CRED||IT|Fintech|Bengaluru||https://cred.club
Meesho||IT|Internet & E-commerce|Bengaluru||https://meesho.com
Ola|ANI Technologies,Ola Cabs|IT|Internet & E-commerce|Bengaluru||https://www.olacabs.com
Ola Electric||Non-IT|Automobile|Bengaluru||https://olaelectric.com
Nykaa|FSN E-Commerce|IT|Internet & E-commerce|Mumbai||https://www.nykaa.com
BYJU'S|Byjus,Think and Learn|IT|Edtech|Bengaluru||https://byjus.com
Unacademy||IT|Edtech|Bengaluru||https://unacademy.com
upGrad||IT|Edtech|Mumbai||https://www.upgrad.com
PhysicsWallah|PW|IT|Edtech|Noida||https://www.pw.live
Dream11|Dream Sports|IT|Internet & E-commerce|Mumbai||https://www.dream11.com
Groww||IT|Fintech|Bengaluru||https://groww.in
Freshworks||IT|Software Product|Chennai||https://www.freshworks.com
Zoho|Zoho Corporation|IT|Software Product|Chennai||https://www.zoho.com
Postman||IT|Software Product|Bengaluru||https://www.postman.com
BrowserStack||IT|Software Product|Mumbai||https://www.browserstack.com
Chargebee||IT|Software Product|Chennai||https://www.chargebee.com
InMobi||IT|Software Product|Bengaluru||https://www.inmobi.com
ShareChat|Moj|IT|Internet & E-commerce|Bengaluru||https://sharechat.com
Dailyhunt|VerSe Innovation|IT|Internet & E-commerce|Bengaluru||https://www.dailyhunt.in
Lenskart||Non-IT|Retail|Faridabad||https://www.lenskart.com
PolicyBazaar|PB Fintech|IT|Fintech|Gurugram||https://www.policybazaar.com
Zepto||IT|Internet & E-commerce|Mumbai||https://www.zeptonow.com
Blinkit|Grofers|IT|Internet & E-commerce|Gurugram||https://blinkit.com
BigBasket||IT|Internet & E-commerce|Bengaluru||https://www.bigbasket.com
Myntra||IT|Internet & E-commerce|Bengaluru||https://www.myntra.com
Ajio||IT|Internet & E-commerce|Bengaluru||https://www.ajio.com
MakeMyTrip||IT|Travel & Tourism|Gurugram||https://www.makemytrip.com
ixigo|Le Travenues Technology|IT|Travel & Tourism|Gurugram||https://www.ixigo.com
OYO|Oravel Stays|IT|Travel & Tourism|Gurugram||https://www.oyorooms.com
Cars24||IT|Internet & E-commerce|Gurugram||https://www.cars24.com
CarDekho||IT|Internet & E-commerce|Jaipur||https://www.cardekho.com
Delhivery||IT|Logistics & Transport|Gurugram||https://www.delhivery.com
Rapido||IT|Internet & E-commerce|Bengaluru||https://rapido.bike
Urban Company|UrbanClap|IT|Internet & E-commerce|Gurugram||https://www.urbancompany.com
Pine Labs||IT|Fintech|Noida||https://www.pinelabs.com
Juspay||IT|Fintech|Bengaluru||https://juspay.io
Cashfree Payments|Cashfree|IT|Fintech|Bengaluru||https://www.cashfree.com
Slice||IT|Fintech|Bengaluru||https://www.sliceit.com
Navi|Navi Technologies|IT|Fintech|Bengaluru||https://navi.com
Licious||Non-IT|Agriculture & Food Processing|Bengaluru||https://www.licious.in
Honasa Consumer|Mamaearth|Non-IT|FMCG|Gurugram||https://honasa.in
boAt|Imagine Marketing|Non-IT|Consumer Durables|New Delhi||https://www.boat-lifestyle.com
Zeta||IT|Fintech|Bengaluru||https://www.zeta.tech
Sprinklr||IT|Software Product|New York||https://www.sprinklr.com
Druva||IT|Software Product|Sunnyvale||https://www.druva.com
Icertis||IT|Software Product|Bellevue||https://www.icertis.com
Darwinbox||IT|Software Product|Hyderabad||https://darwinbox.com
Gupshup||IT|Software Product|San Francisco||https://www.gupshup.io
Innovaccer||IT|Software Product|San Francisco||https://innovaccer.com
Fractal Analytics|Fractal|IT|IT Services & Consulting|Mumbai||https://fractal.ai
Mu Sigma||IT|IT Services & Consulting|Bengaluru||https://www.mu-sigma.com
Tredence||IT|IT Services & Consulting|San Jose||https://www.tredence.com
LatentView Analytics|LatentView|IT|IT Services & Consulting|Chennai||https://www.latentview.com
Quantiphi||IT|IT Services & Consulting|Marlborough||https://quantiphi.com
Tiger Analytics||IT|IT Services & Consulting|Santa Clara||https://www.tigeranalytics.com
Reliance Industries|RIL,Reliance|Non-IT|Conglomerate|Mumbai|10,000+|https://www.ril.com
Reliance Jio|Jio,Jio Platforms|Non-IT|Telecom & Network Services|Mumbai|10,000+|https://www.jio.com
Reliance Retail||Non-IT|Retail|Mumbai|10,000+|https://www.relianceretail.com
Bharti Airtel|Airtel|Non-IT|Telecom & Network Services|New Delhi|10,000+|https://www.airtel.in
Vodafone Idea|Vi,Vodafone,Idea|Non-IT|Telecom & Network Services|Mumbai||https://www.myvi.in
BSNL|Bharat Sanchar Nigam|Non-IT|Telecom & Network Services|New Delhi||https://www.bsnl.co.in
Tata Steel||Non-IT|Metals & Mining|Mumbai|10,000+|https://www.tatasteel.com
Tata Motors|TML|Non-IT|Automobile|Mumbai|10,000+|https://www.tatamotors.com
Tata Power||Non-IT|Power & Utilities|Mumbai||https://www.tatapower.com
Tata Consumer Products|Tata Tea,Tata Global Beverages|Non-IT|FMCG|Mumbai||https://www.tataconsumer.com
Titan Company|Titan,Tanishq|Non-IT|Retail|Bengaluru||https://www.titancompany.in
Tata Chemicals||Non-IT|Chemicals|Mumbai||https://www.tatachemicals.com
Trent|Westside,Zudio|Non-IT|Retail|Mumbai||https://www.mytrent.com
Indian Oil Corporation|IOCL,IndianOil,IOC|Non-IT|Energy, Oil & Gas|New Delhi|10,000+|https://iocl.com
ONGC|Oil and Natural Gas Corporation|Non-IT|Energy, Oil & Gas|New Delhi|10,000+|https://ongcindia.com
Bharat Petroleum|BPCL|Non-IT|Energy, Oil & Gas|Mumbai||https://www.bharatpetroleum.in
Hindustan Petroleum|HPCL|Non-IT|Energy, Oil & Gas|Mumbai||https://www.hindustanpetroleum.com
GAIL India|GAIL|Non-IT|Energy, Oil & Gas|New Delhi||https://gailonline.com
NTPC||Non-IT|Power & Utilities|New Delhi|10,000+|https://www.ntpc.co.in
Power Grid Corporation|PGCIL,Powergrid|Non-IT|Power & Utilities|Gurugram||https://www.powergrid.in
Coal India||Non-IT|Metals & Mining|Kolkata|10,000+|https://www.coalindia.in
SAIL|Steel Authority of India|Non-IT|Metals & Mining|New Delhi|10,000+|https://sail.co.in
NMDC||Non-IT|Metals & Mining|Hyderabad||https://www.nmdc.co.in
Hindalco Industries|Hindalco|Non-IT|Metals & Mining|Mumbai||https://www.hindalco.com
JSW Steel|JSW|Non-IT|Metals & Mining|Mumbai||https://www.jsw.in
Vedanta||Non-IT|Metals & Mining|Mumbai||https://www.vedantalimited.com
Adani Enterprises|Adani Group|Non-IT|Conglomerate|Ahmedabad||https://www.adani.com
Adani Ports|APSEZ|Non-IT|Logistics & Transport|Ahmedabad||https://www.adaniports.com
Adani Green Energy||Non-IT|Power & Utilities|Ahmedabad||https://www.adanigreenenergy.com
UltraTech Cement||Non-IT|Cement & Construction|Mumbai||https://www.ultratechcement.com
ACC Limited|ACC|Non-IT|Cement & Construction|Mumbai||https://www.acclimited.com
Ambuja Cements||Non-IT|Cement & Construction|Ahmedabad||https://www.ambujacement.com
Grasim Industries|Grasim|Non-IT|Conglomerate|Mumbai||https://www.grasim.com
Larsen & Toubro|L&T,L and T|Non-IT|Infrastructure|Mumbai|10,000+|https://www.larsentoubro.com
BHEL|Bharat Heavy Electricals|Non-IT|Power & Utilities|New Delhi|10,000+|https://www.bhel.com
Hindustan Aeronautics|HAL|Non-IT|Defence & Aerospace|Bengaluru||https://hal-india.co.in
Bharat Electronics|BEL|Non-IT|Defence & Aerospace|Bengaluru||https://www.bel-india.in
DRDO||Non-IT|Defence & Aerospace|New Delhi||https://www.drdo.gov.in
ISRO|Indian Space Research Organisation|Non-IT|Defence & Aerospace|Bengaluru||https://www.isro.gov.in
Bharat Forge||Non-IT|Auto Components|Pune||https://www.bharatforge.com
Mahindra & Mahindra|M&M,Mahindra|Non-IT|Automobile|Mumbai|10,000+|https://www.mahindra.com
Maruti Suzuki|Maruti,MSIL|Non-IT|Automobile|New Delhi|10,000+|https://www.marutisuzuki.com
Hero MotoCorp|Hero Honda,Hero|Non-IT|Automobile|New Delhi||https://www.heromotocorp.com
Bajaj Auto|Bajaj|Non-IT|Automobile|Pune||https://www.bajajauto.com
TVS Motor Company|TVS|Non-IT|Automobile|Chennai||https://www.tvsmotor.com
Eicher Motors|Royal Enfield|Non-IT|Automobile|New Delhi||https://www.eichermotors.com
Ashok Leyland||Non-IT|Automobile|Chennai||https://www.ashokleyland.com
Hyundai Motor India|Hyundai|Non-IT|Automobile|Gurugram||https://www.hyundai.com/in
Kia India|Kia|Non-IT|Automobile|Anantapur||https://www.kia.com/in
Toyota Kirloskar Motor|Toyota India|Non-IT|Automobile|Bengaluru||https://www.toyotabharat.com
Honda Cars India|Honda|Non-IT|Automobile|Greater Noida||https://www.hondacarindia.com
MRF|Madras Rubber Factory|Non-IT|Auto Components|Chennai||https://www.mrftyres.com
Apollo Tyres||Non-IT|Auto Components|Gurugram||https://www.apollotyres.com
CEAT||Non-IT|Auto Components|Mumbai||https://www.ceat.com
Bosch|Bosch India,Robert Bosch|Non-IT|Auto Components|Gerlingen||https://www.bosch.com
Hindustan Unilever|HUL,Unilever India|Non-IT|FMCG|Mumbai|10,000+|https://www.hul.co.in
ITC Limited|ITC|Non-IT|FMCG|Kolkata|10,000+|https://www.itcportal.com
Nestle India|Nestlé India,Nestle|Non-IT|FMCG|Gurugram||https://www.nestle.in
Britannia Industries|Britannia|Non-IT|FMCG|Bengaluru||https://www.britannia.co.in
Dabur India|Dabur|Non-IT|FMCG|Ghaziabad||https://www.dabur.com
Godrej Consumer Products|Godrej|Non-IT|FMCG|Mumbai||https://www.godrejcp.com
Marico||Non-IT|FMCG|Mumbai||https://marico.com
Colgate-Palmolive India|Colgate|Non-IT|FMCG|Mumbai||https://www.colgatepalmolive.co.in
Procter & Gamble India|P&G|Non-IT|FMCG|Mumbai||https://in.pg.com
Amul|GCMMF,Gujarat Cooperative Milk Marketing Federation|Non-IT|Agriculture & Food Processing|Anand||https://amul.com
Haldiram's|Haldirams|Non-IT|FMCG|Nagpur||https://www.haldirams.com
Parle Products|Parle|Non-IT|FMCG|Mumbai||https://www.parleproducts.com
Bisleri||Non-IT|FMCG|Mumbai||https://www.bisleri.com
Patanjali Ayurved|Patanjali|Non-IT|FMCG|Haridwar||https://www.patanjaliayurved.net
Asian Paints||Non-IT|Chemicals|Mumbai||https://www.asianpaints.com
Berger Paints||Non-IT|Chemicals|Kolkata||https://www.bergerpaints.com
Pidilite Industries|Pidilite,Fevicol|Non-IT|Chemicals|Mumbai||https://www.pidilite.com
Havells India|Havells|Non-IT|Consumer Durables|Noida||https://havells.com
Voltas||Non-IT|Consumer Durables|Mumbai||https://www.voltas.com
Blue Star||Non-IT|Consumer Durables|Mumbai||https://www.bluestarindia.com
Whirlpool of India|Whirlpool|Non-IT|Consumer Durables|Gurugram||https://www.whirlpoolindia.com
Crompton Greaves Consumer|Crompton|Non-IT|Consumer Durables|Mumbai||https://www.crompton.co.in
Bajaj Electricals||Non-IT|Consumer Durables|Mumbai||https://www.bajajelectricals.com
Siemens|Siemens India|Non-IT|Industrial & Engineering|Munich||https://www.siemens.com
ABB|ABB India|Non-IT|Industrial & Engineering|Zurich||https://global.abb
Schneider Electric|Schneider|Non-IT|Industrial & Engineering|Rueil-Malmaison||https://www.se.com
Honeywell||Non-IT|Industrial & Engineering|Charlotte||https://www.honeywell.com
General Electric|GE|Non-IT|Industrial & Engineering|Boston||https://www.ge.com
3M||Non-IT|Industrial & Engineering|Saint Paul||https://www.3m.com
Sun Pharmaceutical|Sun Pharma|Non-IT|Pharma & Healthcare|Mumbai||https://sunpharma.com
Dr. Reddy's Laboratories|Dr Reddys,DRL|Non-IT|Pharma & Healthcare|Hyderabad||https://www.drreddys.com
Cipla||Non-IT|Pharma & Healthcare|Mumbai||https://www.cipla.com
Lupin||Non-IT|Pharma & Healthcare|Mumbai||https://www.lupin.com
Zydus Lifesciences|Zydus,Cadila|Non-IT|Pharma & Healthcare|Ahmedabad||https://www.zyduslife.com
Aurobindo Pharma|Aurobindo|Non-IT|Pharma & Healthcare|Hyderabad||https://www.aurobindo.com
Biocon||Non-IT|Pharma & Healthcare|Bengaluru||https://www.biocon.com
Divi's Laboratories|Divis Labs|Non-IT|Pharma & Healthcare|Hyderabad||https://www.divislabs.com
Pfizer||Non-IT|Pharma & Healthcare|New York||https://www.pfizer.com
Novartis||Non-IT|Pharma & Healthcare|Basel||https://www.novartis.com
Johnson & Johnson|J&J|Non-IT|Pharma & Healthcare|New Brunswick||https://www.jnj.com
Apollo Hospitals|Apollo|Non-IT|Hospitals|Chennai||https://www.apollohospitals.com
Fortis Healthcare|Fortis|Non-IT|Hospitals|Gurugram||https://www.fortishealthcare.com
Max Healthcare|Max Hospital|Non-IT|Hospitals|New Delhi||https://www.maxhealthcare.in
Narayana Health||Non-IT|Hospitals|Bengaluru||https://www.narayanahealth.org
Manipal Hospitals|Manipal|Non-IT|Hospitals|Bengaluru||https://www.manipalhospitals.com
Medanta|Global Health|Non-IT|Hospitals|Gurugram||https://www.medanta.org
AIIMS|All India Institute of Medical Sciences|Non-IT|Hospitals|New Delhi||https://www.aiims.edu
HDFC Bank|HDFC|Non-IT|Banking & Financial Services|Mumbai|10,000+|https://www.hdfcbank.com
ICICI Bank|ICICI|Non-IT|Banking & Financial Services|Mumbai|10,000+|https://www.icicibank.com
State Bank of India|SBI|Non-IT|Banking & Financial Services|Mumbai|10,000+|https://sbi.co.in
Axis Bank|Axis|Non-IT|Banking & Financial Services|Mumbai|10,000+|https://www.axisbank.com
Kotak Mahindra Bank|Kotak|Non-IT|Banking & Financial Services|Mumbai||https://www.kotak.com
IndusInd Bank|IndusInd|Non-IT|Banking & Financial Services|Mumbai||https://www.indusind.com
Yes Bank||Non-IT|Banking & Financial Services|Mumbai||https://www.yesbank.in
Punjab National Bank|PNB|Non-IT|Banking & Financial Services|New Delhi||https://www.pnbindia.in
Bank of Baroda|BoB|Non-IT|Banking & Financial Services|Vadodara||https://www.bankofbaroda.in
Canara Bank||Non-IT|Banking & Financial Services|Bengaluru||https://canarabank.com
Union Bank of India||Non-IT|Banking & Financial Services|Mumbai||https://www.unionbankofindia.co.in
IDFC First Bank|IDFC|Non-IT|Banking & Financial Services|Mumbai||https://www.idfcfirstbank.com
RBI|Reserve Bank of India|Non-IT|Banking & Financial Services|Mumbai||https://www.rbi.org.in
Bajaj Finance||Non-IT|Banking & Financial Services|Pune||https://www.bajajfinserv.in
Bajaj Finserv||Non-IT|Banking & Financial Services|Pune||https://www.bajajfinserv.in
HDFC Life|HDFC Standard Life|Non-IT|Insurance|Mumbai||https://www.hdfclife.com
SBI Life Insurance|SBI Life|Non-IT|Insurance|Mumbai||https://www.sbilife.co.in
LIC|Life Insurance Corporation of India|Non-IT|Insurance|Mumbai|10,000+|https://licindia.in
ICICI Prudential Life|ICICI Pru|Non-IT|Insurance|Mumbai||https://www.iciciprulife.com
Muthoot Finance||Non-IT|Banking & Financial Services|Kochi||https://www.muthootfinance.com
Manappuram Finance||Non-IT|Banking & Financial Services|Thrissur||https://www.manappuram.com
Shriram Finance||Non-IT|Banking & Financial Services|Chennai||https://www.shriramfinance.in
IndiGo|InterGlobe Aviation|Non-IT|Aviation|Gurugram||https://www.goindigo.in
Air India||Non-IT|Aviation|New Delhi||https://www.airindia.com
SpiceJet||Non-IT|Aviation|Gurugram||https://www.spicejet.com
Akasa Air||Non-IT|Aviation|Mumbai||https://www.akasaair.com
Indian Railways|Railways|Non-IT|Logistics & Transport|New Delhi|10,000+|https://indianrailways.gov.in
Avenue Supermarts|DMart|Non-IT|Retail|Mumbai||https://www.dmartindia.com
Shoppers Stop||Non-IT|Retail|Mumbai||https://www.shoppersstop.com
Aditya Birla Fashion and Retail|ABFRL,Pantaloons|Non-IT|Retail|Bengaluru||https://www.abfrl.com
Raymond||Non-IT|Textiles & Apparel|Mumbai||https://www.raymond.in
Page Industries|Jockey India|Non-IT|Textiles & Apparel|Bengaluru||https://www.pageind.com
Arvind Limited|Arvind|Non-IT|Textiles & Apparel|Ahmedabad||https://www.arvind.com
Indian Hotels Company|IHCL,Taj Hotels,Taj|Non-IT|Hospitality & Food|Mumbai||https://www.ihcltata.com
Oberoi Hotels|EIH,The Oberoi Group|Non-IT|Hospitality & Food|New Delhi||https://www.oberoihotels.com
Lemon Tree Hotels|Lemon Tree|Non-IT|Hospitality & Food|New Delhi||https://www.lemontreehotels.com
Jubilant FoodWorks|Domino's India,Dominos|Non-IT|Hospitality & Food|Noida||https://www.jubilantfoodworks.com
McDonald's India|McDonalds|Non-IT|Hospitality & Food|Mumbai||https://www.mcdonaldsindia.com
Starbucks||Non-IT|Hospitality & Food|Seattle||https://www.starbucks.com
Cafe Coffee Day|CCD|Non-IT|Hospitality & Food|Bengaluru||https://www.cafecoffeeday.com
DLF||Non-IT|Real Estate|Gurugram||https://www.dlf.in
Godrej Properties||Non-IT|Real Estate|Mumbai||https://www.godrejproperties.com
Prestige Group|Prestige Estates|Non-IT|Real Estate|Bengaluru||https://www.prestigeconstructions.com
Sobha Limited|Sobha|Non-IT|Real Estate|Bengaluru||https://www.sobha.com
Oberoi Realty||Non-IT|Real Estate|Mumbai||https://oberoirealty.com
Lodha|Macrotech Developers|Non-IT|Real Estate|Mumbai||https://www.lodhagroup.in
Brigade Group|Brigade Enterprises|Non-IT|Real Estate|Bengaluru||https://www.brigadegroup.com
Embassy Group|Embassy|Non-IT|Real Estate|Bengaluru||https://www.embassyindia.com
GMR Group|GMR|Non-IT|Infrastructure|Bengaluru||https://www.gmrgroup.in
IRB Infrastructure|IRB|Non-IT|Infrastructure|Mumbai||https://www.irb.co.in
NCC Limited|NCC|Non-IT|Infrastructure|Hyderabad||https://www.nccltd.in
Zee Entertainment|Zee|Non-IT|Media & Entertainment|Mumbai||https://www.zee.com
Sun TV Network|Sun TV|Non-IT|Media & Entertainment|Chennai||https://www.suntv.in
Times Group|Times of India,Bennett Coleman|Non-IT|Media & Entertainment|Mumbai||https://timesgroup.com
Network18|News18|Non-IT|Media & Entertainment|Noida||https://www.nw18.com
JioStar|Star India,Hotstar,JioHotstar|Non-IT|Media & Entertainment|Mumbai||https://www.hotstar.com
Blue Dart Express|Blue Dart|Non-IT|Logistics & Transport|Mumbai||https://www.bluedart.com
DTDC||Non-IT|Logistics & Transport|Bengaluru||https://www.dtdc.in
Mahindra Logistics||Non-IT|Logistics & Transport|Mumbai||https://www.mahindralogistics.com
TCI Express|Transport Corporation of India|Non-IT|Logistics & Transport|Gurugram||https://www.tciexpress.in
Safexpress||Non-IT|Logistics & Transport|New Delhi||https://www.safexpress.com
Maersk|A.P. Moller-Maersk|Non-IT|Logistics & Transport|Copenhagen||https://www.maersk.com
DHL|DHL Express|Non-IT|Logistics & Transport|Bonn||https://www.dhl.com
FedEx||Non-IT|Logistics & Transport|Memphis||https://www.fedex.com
Quess Corp|Quess|Non-IT|Staffing & HR|Bengaluru||https://www.quesscorp.com
TeamLease Services|TeamLease|Non-IT|Staffing & HR|Bengaluru||https://www.teamlease.com
Randstad|Randstad India|Non-IT|Staffing & HR|Diemen||https://www.randstad.com
ManpowerGroup|Manpower|Non-IT|Staffing & HR|Milwaukee||https://www.manpowergroup.com
Adecco||Non-IT|Staffing & HR|Zurich||https://www.adecco.com
Naukri|Info Edge|IT|Internet & E-commerce|Noida||https://www.naukri.com
Deloitte||Non-IT|Consulting & Professional Services|London|10,000+|https://www.deloitte.com
EY|Ernst & Young|Non-IT|Consulting & Professional Services|London|10,000+|https://www.ey.com
PwC|PricewaterhouseCoopers|Non-IT|Consulting & Professional Services|London|10,000+|https://www.pwc.com
KPMG||Non-IT|Consulting & Professional Services|Amstelveen|10,000+|https://kpmg.com
McKinsey & Company|McKinsey|Non-IT|Consulting & Professional Services|New York||https://www.mckinsey.com
Boston Consulting Group|BCG|Non-IT|Consulting & Professional Services|Boston||https://www.bcg.com
Bain & Company|Bain|Non-IT|Consulting & Professional Services|Boston||https://www.bain.com
Toyota Motor|Toyota|Non-IT|Automobile|Toyota City||https://www.toyota-global.com
Volkswagen|VW,Skoda|Non-IT|Automobile|Wolfsburg||https://www.volkswagen-group.com
BMW|BMW Group|Non-IT|Automobile|Munich||https://www.bmwgroup.com
Mercedes-Benz|Mercedes|Non-IT|Automobile|Stuttgart||https://www.mercedes-benz.com
Ford Motor|Ford|Non-IT|Automobile|Dearborn||https://www.ford.com
Tesla||Non-IT|Automobile|Austin||https://www.tesla.com
Unilever||Non-IT|FMCG|London||https://www.unilever.com
PepsiCo|Pepsi|Non-IT|FMCG|Purchase||https://www.pepsico.com
Coca-Cola|The Coca-Cola Company|Non-IT|FMCG|Atlanta||https://www.coca-colacompany.com
Nike||Non-IT|Textiles & Apparel|Beaverton||https://www.nike.com
Adidas||Non-IT|Textiles & Apparel|Herzogenaurach||https://www.adidas.com
IKEA||Non-IT|Retail|Delft||https://www.ikea.com
Shell||Non-IT|Energy, Oil & Gas|London||https://www.shell.com
BP|British Petroleum|Non-IT|Energy, Oil & Gas|London||https://www.bp.com
ExxonMobil|Exxon|Non-IT|Energy, Oil & Gas|Spring||https://corporate.exxonmobil.com
Boeing||Non-IT|Defence & Aerospace|Arlington||https://www.boeing.com
Airbus||Non-IT|Defence & Aerospace|Leiden||https://www.airbus.com
Walmart||Non-IT|Retail|Bentonville||https://corporate.walmart.com
Philips|Royal Philips|Non-IT|Consumer Durables|Amsterdam||https://www.philips.com
Amity University|Amity|Non-IT|Education|Noida||https://www.amity.edu
Vellore Institute of Technology|VIT|Non-IT|Education|Vellore||https://vit.ac.in
Manipal Academy of Higher Education|MAHE|Non-IT|Education|Manipal||https://manipal.edu
"""

SECTOR = {"IT": "IT", "Non-IT": "Non-IT"}


def parse():
    out = []
    for line in RAW.strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 7 or not parts[0]:
            continue
        name, aliases, sector, industry, hq, size, site = parts
        out.append({"name": name, "aliases": aliases, "sector": SECTOR.get(sector, ""), "industry": industry, "location": hq, "size": size, "website": site})
    return out
