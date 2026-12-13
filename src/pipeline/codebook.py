"""Code lists from the official U-DISE 2017-18 Data Capture Format (DCF)."""
SCHMGT = {1:"Dept. of Education",2:"Tribal Welfare Dept.",3:"Local Body",4:"Govt. Aided",5:"Private Unaided (Recognised)",
          6:"Other Govt. Managed",7:"Partially Govt. Aided",8:"Unrecognised",90:"Social Welfare Dept.",91:"Ministry of Labour",
          92:"Kendriya Vidyalaya",93:"Jawahar Navodaya Vidyalaya",94:"Sainik School",95:"Railway School",97:"Madrasa (Recognised)",98:"Madrasa (Unrecognised)"}
MGMT_GROUP = {**{k:"Government" for k in (1,2,3,6,90,91)}, **{k:"Central Govt." for k in (92,93,94,95)},
              4:"Govt. Aided",7:"Govt. Aided",5:"Private Unaided",8:"Unrecognised",97:"Madrasa",98:"Madrasa"}
SCHCAT = {1:"Primary (1-5)",2:"Upper Primary (1-8)",3:"Higher Secondary (1-12)",4:"Upper Primary only (6-8)",5:"Higher Secondary (6-12)",
          6:"Secondary (1-10)",7:"Secondary (6-10)",8:"Secondary only (9-10)",10:"Higher Secondary (9-12)",11:"Higher Secondary only (11-12)"}
RURURB = {1:"Rural",2:"Urban"}
SCHTYPE = {1:"Boys",2:"Girls",3:"Co-educational"}
MEDIUM = {2:"Bengali",4:"Hindi",5:"Kannada",10:"Marathi",16:"Tamil",17:"Telugu",18:"Urdu",19:"English",98:None,99:"Other"}
BLDSTATUS = {1:"Private",2:"Rented",3:"Government",4:"Govt. school in rent-free building",5:"No building",6:"Dilapidated",7:"Under construction"}
BNDRYWALL = {1:"Pucca",2:"Pucca but broken",3:"Barbed wire fencing",4:"Hedges",5:"No boundary wall",6:"Others",7:"Partial",8:"Under construction"}
RESITYPE = {1:"Ashram (Govt.)",2:"Non-ashram (Govt.)",3:"Private",4:"Others",5:"Not residential",6:"KGBV",7:"Model School",8:"Eklavya Model Residential"}
YN3 = {1:"Yes",2:"No",3:"Yes, not functional"}
# WATER: DCF lists sources Hand pump / Well / Tap / Others; numeric codes are not printed in the DCF.
# Inferred from value distribution: 1 hand pump, 2 well, 3 tap, 4 others, 5 none, 9 not reported.  (ASSUMPTION)
WATER = {1:"Hand pump",2:"Well",3:"Tap water",4:"Others",5:"None",9:None}
