"""District names: 2017-18 (31 districts, as recorded) -> current (33 districts).

Sources:
- Mulugu & Narayanpet created 17 Feb 2019 (G.O. final notifications): Mulugu from 9 mandals of
  Jayashankar Bhupalpally; Narayanpet from 11 mandals of Mahabubnagar.
- Aug 2021 (G.O.Ms. 74): Warangal Urban -> Hanumakonda, Warangal Rural -> Warangal, with
  Warangal & Khila Warangal mandals moving to Warangal and Atmakur, Damera, Parkal, Shayampet to Hanumakonda.
Mandal-level moves after 2017-18 that are not listed here are a known limitation.
"""
DISTRICT_2017 = {  # raw DISTNAME -> clean 2017-18 name
    "ADILABAD":"Adilabad","BHADRADRI":"Bhadradri Kothagudem","HYDERBAD":"Hyderabad","JAGTIAL":"Jagtial","JANGAON":"Jangaon",
    "JAYASHANKAR":"Jayashankar Bhupalpally","JOGULAMBA":"Jogulamba Gadwal","KAMAREDDY":"Kamareddy","KARIMNAGAR":"Karimnagar",
    "KHAMMAM":"Khammam","KOMARAM BHEEM":"Kumuram Bheem Asifabad","MAHABUBABAD":"Mahabubabad","MAHABUBNAGAR":"Mahabubnagar",
    "MANCHERIAL":"Mancherial","MEDAK":"Medak","MEDCHAL-MALKAJGIRI":"Medchal-Malkajgiri","NAGARKURNOOL":"Nagarkurnool",
    "NALGONDA":"Nalgonda","NIRMAL":"Nirmal","NIZAMABAD":"Nizamabad","PEDDAPALLI":"Peddapalli","RAJANNA":"Rajanna Sircilla",
    "RANGAREDDY":"Rangareddy","SANGAREDDY":"Sangareddy","SIDDIPET":"Siddipet","SURYAPET":"Suryapet","VIKARABAD":"Vikarabad",
    "WANAPARTHY":"Wanaparthy","WARANGAL RURAL":"Warangal Rural","WARANGAL URBAN":"Warangal Urban","YADADRI":"Yadadri Bhuvanagiri",
}
RENAMED = {"Warangal Urban":"Hanumakonda","Warangal Rural":"Warangal"}
MANDAL_MOVES = {  # (2017 district, raw block name) -> current district
    **{("Jayashankar Bhupalpally",m):"Mulugu" for m in ["MULUG","VENKATAPUR","GOVINDARAOPET","TADVAI","ETURUNAGARAM",
                                                        "KANNAIGUDEM","MANGAPET","VENKATAPURAM","WAZEED"]},
    **{("Mahabubnagar",m):"Narayanpet" for m in ["NARAYANPET","DAMARAGIDDA","DHANWADA","MARIKAL","KOSGI","MADDUR",
                                                 "UTKOOR","NARVA","MAKTHAL","MAGANOOR","KRISHNA"]},
    ("Warangal Urban","WARANGAL"):"Warangal", ("Warangal Urban","KHILLA WARANGAL"):"Warangal",
    **{("Warangal Rural",m):"Hanumakonda" for m in ["ATMAKUR","DAMERA","PARKAL","SHAYAMPET"]},
}
def current_district(d2017: str, block: str) -> str:
    return MANDAL_MOVES.get((d2017, block), RENAMED.get(d2017, d2017))
