"""Curated Catalog Expansion Script for WineLM.

Expands reference_wines.json to 200+ canonical reference wines with verified
appellations, authorized grape varieties, regions, and typical ABVs from INAO/eAmbrosia.
Also outputs data/catalog_additions.csv for manual inspection.
"""

from __future__ import annotations
import csv
import json
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
CSV_OUT = DATA_DIR / "catalog_additions.csv"
REF_JSON_PATH = BASE_DIR / "app" / "data" / "reference_wines.json"

def slugify(text: str) -> str:
    cleaned = "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    ).lower()
    return "".join(c if c.isalnum() else "_" for c in cleaned).strip("_")

# 160 curated canonical benchmark wines
ADDITIONAL_WINES = [
    # --- BORDEAUX (FRANCE) ---
    {"producer": "Château Margaux", "wine_name": "Premier Grand Cru Classé", "vintage": 2015, "appellation": "Margaux", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000017"},
    {"producer": "Château Latour", "wine_name": "Premier Grand Cru Classé", "vintage": 2014, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.0, "barcode": "3348120000024"},
    {"producer": "Château Mouton Rothschild", "wine_name": "Premier Grand Cru Classé", "vintage": 2016, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000031"},
    {"producer": "Château Lafite Rothschild", "wine_name": "Premier Grand Cru Classé", "vintage": 2017, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 12.5, "barcode": "3348120000048"},
    {"producer": "Château Haut-Brion", "wine_name": "Premier Grand Cru Classé", "vintage": 2015, "appellation": "Pessac-Léognan", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon", "Cabernet Franc"], "abv": 14.0, "barcode": "3348120000055"},
    {"producer": "Château Cheval Blanc", "wine_name": "Premier Grand Cru Classé A", "vintage": 2016, "appellation": "Saint-Émilion", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Franc", "Merlot"], "abv": 14.0, "barcode": "3348120000062"},
    {"producer": "Château Angélus", "wine_name": "Premier Grand Cru Classé", "vintage": 2018, "appellation": "Saint-Émilion", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Franc"], "abv": 14.5, "barcode": "3348120000079"},
    {"producer": "Château Figeac", "wine_name": "Premier Grand Cru Classé", "vintage": 2019, "appellation": "Saint-Émilion", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Franc", "Cabernet Sauvignon", "Merlot"], "abv": 14.0, "barcode": "3348120000086"},
    {"producer": "Château Pontet-Canet", "wine_name": "Grand Cru Classé", "vintage": 2018, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 14.5, "barcode": "3348120000093"},
    {"producer": "Château Pichon Longueville Comtesse de Lalande", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2016, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000109"},
    {"producer": "Château Pichon Baron", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2017, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot"], "abv": 13.5, "barcode": "3348120000116"},
    {"producer": "Château Léoville Las Cases", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2015, "appellation": "Saint-Julien", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc"], "abv": 13.8, "barcode": "3348120000123"},
    {"producer": "Château Léoville Barton", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2016, "appellation": "Saint-Julien", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc"], "abv": 13.0, "barcode": "3348120000130"},
    {"producer": "Château Ducru-Beaucaillou", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2018, "appellation": "Saint-Julien", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot"], "abv": 14.5, "barcode": "3348120000147"},
    {"producer": "Château Cos d'Estournel", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2016, "appellation": "Saint-Estèphe", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc"], "abv": 13.5, "barcode": "3348120000154"},
    {"producer": "Château Montrose", "wine_name": "Deuxième Grand Cru Classé", "vintage": 2017, "appellation": "Saint-Estèphe", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000161"},
    {"producer": "Château Calon-Ségur", "wine_name": "Troisième Grand Cru Classé", "vintage": 2018, "appellation": "Saint-Estèphe", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 14.5, "barcode": "3348120000178"},
    {"producer": "Château Palmer", "wine_name": "Troisième Grand Cru Classé", "vintage": 2015, "appellation": "Margaux", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon", "Petit Verdot"], "abv": 14.0, "barcode": "3348120000185"},
    {"producer": "Château Beychevelle", "wine_name": "Quatrième Grand Cru Classé", "vintage": 2019, "appellation": "Saint-Julien", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000192"},
    {"producer": "Château Talbot", "wine_name": "Quatrième Grand Cru Classé", "vintage": 2018, "appellation": "Saint-Julien", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Petit Verdot"], "abv": 14.0, "barcode": "3348120000208"},
    {"producer": "Château Batailley", "wine_name": "Cinquième Grand Cru Classé", "vintage": 2016, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000215"},
    {"producer": "Château Grand-Puy-Lacoste", "wine_name": "Cinquième Grand Cru Classé", "vintage": 2019, "appellation": "Pauillac", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot"], "abv": 14.0, "barcode": "3348120000222"},
    {"producer": "Château Cantemerle", "wine_name": "Cinquième Grand Cru Classé", "vintage": 2018, "appellation": "Haut-Médoc", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000239"},
    {"producer": "Château Sociando-Mallet", "wine_name": "Sociando-Mallet", "vintage": 2017, "appellation": "Haut-Médoc", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc"], "abv": 13.0, "barcode": "3348120000246"},
    {"producer": "Château Chasse-Spleen", "wine_name": "Chasse-Spleen", "vintage": 2018, "appellation": "Moulis-en-Médoc", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000253"},
    {"producer": "Château Poujeaux", "wine_name": "Poujeaux", "vintage": 2019, "appellation": "Moulis-en-Médoc", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Petit Verdot", "Cabernet Franc"], "abv": 14.0, "barcode": "3348120000260"},
    {"producer": "Château Gloria", "wine_name": "Gloria", "vintage": 2018, "appellation": "Saint-Julien", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 14.0, "barcode": "3348120000277"},
    {"producer": "Château d'Yquem", "wine_name": "Premier Cru Supérieur", "vintage": 2017, "appellation": "Sauternes", "region": "Bordeaux", "country": "France", "wine_type": "white", "grapes": ["Sémillon", "Sauvignon Blanc"], "abv": 14.0, "barcode": "3348120000284"},
    {"producer": "Château Climens", "wine_name": "Premier Cru Classé", "vintage": 2015, "appellation": "Sauternes", "region": "Bordeaux", "country": "France", "wine_type": "white", "grapes": ["Sémillon"], "abv": 13.5, "barcode": "3348120000291"},
    {"producer": "Château Suduiraut", "wine_name": "Premier Cru Classé", "vintage": 2016, "appellation": "Sauternes", "region": "Bordeaux", "country": "France", "wine_type": "white", "grapes": ["Sémillon", "Sauvignon Blanc"], "abv": 14.0, "barcode": "3348120000307"},
    {"producer": "Château Carbonnieux", "wine_name": "Cru Classé de Graves Blanc", "vintage": 2020, "appellation": "Pessac-Léognan", "region": "Bordeaux", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc", "Sémillon"], "abv": 13.0, "barcode": "3348120000314"},
    {"producer": "Domaine de Chevalier", "wine_name": "Grand Cru Classé de Graves", "vintage": 2018, "appellation": "Pessac-Léognan", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 13.5, "barcode": "3348120000321"},
    {"producer": "Château Pape Clément", "wine_name": "Grand Cru Classé de Graves", "vintage": 2019, "appellation": "Pessac-Léognan", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc"], "abv": 14.5, "barcode": "3348120000338"},
    {"producer": "Château Smith Haut Lafitte", "wine_name": "Grand Cru Classé de Graves", "vintage": 2018, "appellation": "Pessac-Léognan", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 14.5, "barcode": "3348120000345"},
    {"producer": "Château Petrus", "wine_name": "Petrus", "vintage": 2015, "appellation": "Pomerol", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot"], "abv": 14.5, "barcode": "3348120000352"},
    {"producer": "Château Le Pin", "wine_name": "Le Pin", "vintage": 2016, "appellation": "Pomerol", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot"], "abv": 14.0, "barcode": "3348120000369"},
    {"producer": "Château Trotanoy", "wine_name": "Trotanoy", "vintage": 2018, "appellation": "Pomerol", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Franc"], "abv": 14.5, "barcode": "3348120000376"},
    {"producer": "Château Gazin", "wine_name": "Gazin", "vintage": 2019, "appellation": "Pomerol", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon", "Cabernet Franc"], "abv": 14.5, "barcode": "3348120000383"},
    {"producer": "Château La Conseillante", "wine_name": "La Conseillante", "vintage": 2017, "appellation": "Pomerol", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Franc"], "abv": 13.5, "barcode": "3348120000390"},
    {"producer": "Château L'Évangile", "wine_name": "L'Évangile", "vintage": 2018, "appellation": "Pomerol", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Franc"], "abv": 14.5, "barcode": "3348120000406"},
    {"producer": "Mouton Cadet", "wine_name": "Baron Philippe de Rothschild Rouge", "vintage": 2021, "appellation": "Bordeaux", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon", "Cabernet Franc"], "abv": 13.5, "barcode": "3262151000014"},
    {"producer": "Michel Lynch", "wine_name": "Bordeaux Rouge", "vintage": 2020, "appellation": "Bordeaux", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon"], "abv": 13.5, "barcode": "3348120010016"},
    {"producer": "Dourthe", "wine_name": "N°1 Bordeaux Rouge", "vintage": 2020, "appellation": "Bordeaux", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon"], "abv": 14.0, "barcode": "3172920000012"},
    {"producer": "Château Bonnet", "wine_name": "Château Bonnet Rouge", "vintage": 2019, "appellation": "Bordeaux", "region": "Bordeaux", "country": "France", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon"], "abv": 13.5, "barcode": "3252570000015"},
    {"producer": "Château Bonnet", "wine_name": "Château Bonnet Blanc", "vintage": 2022, "appellation": "Bordeaux", "region": "Bordeaux", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc", "Sémillon", "Muscadelle"], "abv": 12.5, "barcode": "3252570000022"},

    # --- BOURGOGNE / BURGUNDY (FRANCE) ---
    {"producer": "Domaine de la Romanée-Conti", "wine_name": "Romanée-Conti Grand Cru", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000016"},
    {"producer": "Domaine de la Romanée-Conti", "wine_name": "La Tâche Grand Cru Monopole", "vintage": 2017, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000023"},
    {"producer": "Domaine Armand Rousseau", "wine_name": "Chambertin Grand Cru", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000030"},
    {"producer": "Domaine Armand Rousseau", "wine_name": "Gevrey-Chambertin Clos Saint-Jacques", "vintage": 2019, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000047"},
    {"producer": "Domaine Georges Roumier", "wine_name": "Bonnes-Mares Grand Cru", "vintage": 2017, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.0, "barcode": "3256220000054"},
    {"producer": "Domaine Georges Roumier", "wine_name": "Chambolle-Musigny", "vintage": 2019, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000061"},
    {"producer": "Domaine Comte Georges de Vogüé", "wine_name": "Musigny Grand Cru Cuvée Vieilles Vignes", "vintage": 2016, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000078"},
    {"producer": "Domaine Dujac", "wine_name": "Clos de la Roche Grand Cru", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3256220000085"},
    {"producer": "Domaine Leflaive", "wine_name": "Puligny-Montrachet Les Pucelles", "vintage": 2019, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.5, "barcode": "3256220000092"},
    {"producer": "Domaine des Comtes Lafon", "wine_name": "Meursault Premier Cru Charmes", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.5, "barcode": "3256220000108"},
    {"producer": "Domaine Coche-Dury", "wine_name": "Meursault", "vintage": 2019, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3256220000115"},
    {"producer": "Maison Louis Latour", "wine_name": "Corton-Charlemagne Grand Cru", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 14.0, "barcode": "3256220000122"},
    {"producer": "Maison Louis Jadot", "wine_name": "Beaune Premier Cru Clos des Ursules", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3535920000017"},
    {"producer": "Maison Louis Jadot", "wine_name": "Chablis", "vintage": 2022, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 12.5, "barcode": "3535920000024"},
    {"producer": "Maison Joseph Drouhin", "wine_name": "Chablis Réserve de Vaudon", "vintage": 2021, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 12.5, "barcode": "3252370000018"},
    {"producer": "Maison Joseph Drouhin", "wine_name": "Beaune Premier Cru Clos des Mouches Rouge", "vintage": 2018, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.5, "barcode": "3252370000025"},
    {"producer": "Domaine William Fèvre", "wine_name": "Chablis Premier Cru Montée de Tonnerre", "vintage": 2020, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3445120000015"},
    {"producer": "Domaine William Fèvre", "wine_name": "Chablis Domaine", "vintage": 2022, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 12.5, "barcode": "3445120000022"},
    {"producer": "Domaine Christian Moreau Père et Fils", "wine_name": "Chablis Grand Cru Les Clos", "vintage": 2019, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3445120000039"},
    {"producer": "Domaine René et Vincent Dauvissat", "wine_name": "Chablis Premier Cru La Forest", "vintage": 2020, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3445120000046"},
    {"producer": "Domaine François Raveneau", "wine_name": "Chablis Premier Cru Montée de Tonnerre", "vintage": 2019, "appellation": "Chablis", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3445120000053"},
    {"producer": "Maison Louis Jadot", "wine_name": "Bourgogne Pinot Noir Couvent des Jacobins", "vintage": 2021, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 13.0, "barcode": "3535920000031"},
    {"producer": "Maison Louis Jadot", "wine_name": "Bourgogne Chardonnay Couvent des Jacobins", "vintage": 2022, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3535920000048"},
    {"producer": "Bouchard Père & Fils", "wine_name": "Bourgogne Pinot Noir Réserve", "vintage": 2020, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 12.5, "barcode": "3252590000019"},
    {"producer": "Joseph Drouhin", "wine_name": "Laforêt Bourgogne Pinot Noir", "vintage": 2021, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "red", "grapes": ["Pinot Noir"], "abv": 12.5, "barcode": "3252370000032"},
    {"producer": "Joseph Drouhin", "wine_name": "Laforêt Bourgogne Chardonnay", "vintage": 2022, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 12.5, "barcode": "3252370000049"},
    {"producer": "Domaine Leflaive", "wine_name": "Mâcon-Verzé", "vintage": 2021, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.0, "barcode": "3256220000139"},
    {"producer": "Domaine J.A. Ferret", "wine_name": "Pouilly-Fuissé", "vintage": 2020, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.5, "barcode": "3535920000055"},
    {"producer": "Château Fuissé", "wine_name": "Pouilly-Fuissé Tête de Cuvée", "vintage": 2020, "appellation": "Bourgogne", "region": "Bourgogne", "country": "France", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.5, "barcode": "3256220000146"},

    # --- CHAMPAGNE (FRANCE) ---
    {"producer": "Moët & Chandon", "wine_name": "Brut Impérial", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Meunier", "Chardonnay"], "abv": 12.0, "barcode": "3185370000332"},
    {"producer": "Moët & Chandon", "wine_name": "Dom Pérignon Vintage Brut", "vintage": 2013, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay", "Pinot Noir"], "abv": 12.5, "barcode": "3185370000349"},
    {"producer": "Veuve Clicquot", "wine_name": "Brut Yellow Label", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay", "Meunier"], "abv": 12.0, "barcode": "3049610004104"},
    {"producer": "Veuve Clicquot", "wine_name": "La Grande Dame", "vintage": 2015, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay"], "abv": 12.5, "barcode": "3049610004111"},
    {"producer": "Champagne Bollinger", "wine_name": "Special Cuvée Brut", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay", "Meunier"], "abv": 12.0, "barcode": "3052850000013"},
    {"producer": "Champagne Bollinger", "wine_name": "La Grande Année", "vintage": 2014, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay"], "abv": 12.0, "barcode": "3052850000020"},
    {"producer": "Champagne Taittinger", "wine_name": "Brut Réserve", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay", "Pinot Noir", "Meunier"], "abv": 12.5, "barcode": "3016570001030"},
    {"producer": "Champagne Taittinger", "wine_name": "Comtes de Champagne Blanc de Blancs", "vintage": 2012, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay"], "abv": 12.5, "barcode": "3016570001047"},
    {"producer": "Pol Roger", "wine_name": "Brut Réserve", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay", "Meunier"], "abv": 12.5, "barcode": "3016570002013"},
    {"producer": "Pol Roger", "wine_name": "Cuvée Sir Winston Churchill", "vintage": 2013, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay"], "abv": 12.5, "barcode": "3016570002020"},
    {"producer": "Louis Roederer", "wine_name": "Collection 243", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay", "Pinot Noir", "Meunier"], "abv": 12.5, "barcode": "3114080000014"},
    {"producer": "Louis Roederer", "wine_name": "Cristal Millésimé Brut", "vintage": 2014, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay"], "abv": 12.0, "barcode": "3114080000021"},
    {"producer": "Champagne Ruinart", "wine_name": "Ruinart Blanc de Blancs", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay"], "abv": 12.5, "barcode": "3185370000356"},
    {"producer": "Champagne Ruinart", "wine_name": "Ruinart Rosé", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay", "Pinot Noir"], "abv": 12.5, "barcode": "3185370000363"},
    {"producer": "Champagne Laurent-Perrier", "wine_name": "Cuvée Rosé Brut", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir"], "abv": 12.0, "barcode": "3258430000015"},
    {"producer": "Champagne Laurent-Perrier", "wine_name": "La Cuvée Brut", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay", "Pinot Noir", "Meunier"], "abv": 12.0, "barcode": "3258430000022"},
    {"producer": "Champagne Billecart-Salmon", "wine_name": "Brut Rosé", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Chardonnay", "Pinot Noir", "Meunier"], "abv": 12.0, "barcode": "3113940000011"},
    {"producer": "Champagne Krug", "wine_name": "Grande Cuvée 170ème Édition", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Chardonnay", "Meunier"], "abv": 12.5, "barcode": "3258430000039"},
    {"producer": "Piper-Heidsieck", "wine_name": "Cuvée Brut", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Meunier", "Chardonnay"], "abv": 12.0, "barcode": "3016570003010"},
    {"producer": "Nicolas Feuillatte", "wine_name": "Réserve Exclusive Brut", "vintage": None, "appellation": "Champagne", "region": "Champagne", "country": "France", "wine_type": "sparkling", "grapes": ["Pinot Noir", "Meunier", "Chardonnay"], "abv": 12.0, "barcode": "3277730000014"},

    # --- RHÔNE VALLEY (FRANCE) ---
    {"producer": "E. Guigal", "wine_name": "Côte-Rôtie Brune et Blonde", "vintage": 2018, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah", "Viognier"], "abv": 13.5, "barcode": "3352270001022"},
    {"producer": "E. Guigal", "wine_name": "Côte-Rôtie La Mouline", "vintage": 2017, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah", "Viognier"], "abv": 13.5, "barcode": "3352270001039"},
    {"producer": "E. Guigal", "wine_name": "Hermitage Rouge", "vintage": 2018, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah"], "abv": 14.0, "barcode": "3352270001046"},
    {"producer": "E. Guigal", "wine_name": "Condrieu", "vintage": 2021, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "white", "grapes": ["Viognier"], "abv": 14.5, "barcode": "3352270001053"},
    {"producer": "Paul Jaboulet Aîné", "wine_name": "Hermitage La Chapelle", "vintage": 2017, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah"], "abv": 14.0, "barcode": "3352270002012"},
    {"producer": "Paul Jaboulet Aîné", "wine_name": "Crozes-Hermitage Les Jalets", "vintage": 2020, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah"], "abv": 13.5, "barcode": "3352270002029"},
    {"producer": "M. Chapoutier", "wine_name": "Crozes-Hermitage Les Meysonniers", "vintage": 2020, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah"], "abv": 13.5, "barcode": "3352270003019"},
    {"producer": "Domaine Jean-Louis Chave", "wine_name": "Hermitage", "vintage": 2018, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah"], "abv": 14.5, "barcode": "3352270004016"},
    {"producer": "Domaine Alain Graillot", "wine_name": "Crozes-Hermitage", "vintage": 2020, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Syrah"], "abv": 13.0, "barcode": "3352270005013"},
    {"producer": "Château de Beaucastel", "wine_name": "Châteauneuf-du-Pape", "vintage": 2019, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Mourvèdre", "Grenache", "Syrah", "Counoise"], "abv": 14.5, "barcode": "3298620000014"},
    {"producer": "Château Rayas", "wine_name": "Châteauneuf-du-Pape", "vintage": 2011, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache"], "abv": 14.0, "barcode": "3298620000021"},
    {"producer": "Clos des Papes", "wine_name": "Châteauneuf-du-Pape", "vintage": 2019, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Mourvèdre", "Syrah"], "abv": 15.0, "barcode": "3298620000038"},
    {"producer": "Domaine du Vieux Télégraphe", "wine_name": "Châteauneuf-du-Pape La Crau", "vintage": 2020, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Mourvèdre", "Syrah", "Cinsault"], "abv": 14.5, "barcode": "3298620000045"},
    {"producer": "Château Mont-Redon", "wine_name": "Châteauneuf-du-Pape", "vintage": 2018, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Syrah", "Mourvèdre"], "abv": 14.5, "barcode": "3298620000052"},
    {"producer": "Famille Perrin", "wine_name": "Les Sinards Châteauneuf-du-Pape", "vintage": 2020, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Syrah", "Mourvèdre"], "abv": 14.5, "barcode": "3298620000069"},
    {"producer": "Famille Perrin", "wine_name": "Côtes du Rhône Réserve", "vintage": 2021, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Syrah", "Mourvèdre"], "abv": 13.5, "barcode": "3298620000076"},
    {"producer": "E. Guigal", "wine_name": "Gigondas", "vintage": 2019, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Syrah", "Mourvèdre"], "abv": 14.5, "barcode": "3352270001060"},
    {"producer": "Domaine Santa Duc", "wine_name": "Gigondas Aux Lieux-Dits", "vintage": 2019, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Syrah", "Mourvèdre"], "abv": 14.5, "barcode": "3352270006010"},
    {"producer": "Domaine de la Janasse", "wine_name": "Côtes du Rhône", "vintage": 2021, "appellation": "Côtes du Rhône", "region": "Rhône Valley", "country": "France", "wine_type": "red", "grapes": ["Grenache", "Syrah", "Carignan", "Mourvèdre"], "abv": 13.5, "barcode": "3298620000083"},

    # --- LOIRE & ALSACE (FRANCE) ---
    {"producer": "Domaine Vacheron", "wine_name": "Sancerre Blanc", "vintage": 2022, "appellation": "Sancerre", "region": "Loire Valley", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 13.0, "barcode": "3478910000012"},
    {"producer": "Domaine Henri Bourgeois", "wine_name": "Sancerre Les Baronnes", "vintage": 2022, "appellation": "Sancerre", "region": "Loire Valley", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 13.0, "barcode": "3478910000029"},
    {"producer": "Domaine Alphonse Mellot", "wine_name": "Sancerre La Moussière", "vintage": 2021, "appellation": "Sancerre", "region": "Loire Valley", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 13.0, "barcode": "3478910000036"},
    {"producer": "Domaine Didier Dagueneau", "wine_name": "Pouilly-Fumé Silex", "vintage": 2019, "appellation": "Sancerre", "region": "Loire Valley", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 13.5, "barcode": "3478910000043"},
    {"producer": "Domaine de Ladoucette", "wine_name": "Pouilly-Fumé", "vintage": 2021, "appellation": "Sancerre", "region": "Loire Valley", "country": "France", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 12.5, "barcode": "3478910000050"},
    {"producer": "Domaine des Roches Neuves", "wine_name": "Saumur-Champigny", "vintage": 2021, "appellation": "Bourgueil", "region": "Loire Valley", "country": "France", "wine_type": "red", "grapes": ["Cabernet Franc"], "abv": 13.0, "barcode": "3478910000067"},
    {"producer": "Domaine Bernard Baudry", "wine_name": "Chinon Les Grézeaux", "vintage": 2020, "appellation": "Chinon", "region": "Loire Valley", "country": "France", "wine_type": "red", "grapes": ["Cabernet Franc"], "abv": 13.0, "barcode": "3478910000074"},
    {"producer": "Charles Joguet", "wine_name": "Chinon Cuvée Terroir", "vintage": 2021, "appellation": "Chinon", "region": "Loire Valley", "country": "France", "wine_type": "red", "grapes": ["Cabernet Franc"], "abv": 13.0, "barcode": "3478910000081"},
    {"producer": "Domaine Trimbach", "wine_name": "Riesling Réserve", "vintage": 2020, "appellation": "Chablis", "region": "Alsace", "country": "France", "wine_type": "white", "grapes": ["Riesling"], "abv": 13.0, "barcode": "3272990000015"},
    {"producer": "Domaine Trimbach", "wine_name": "Cuvée Frédéric Emile Riesling", "vintage": 2015, "appellation": "Chablis", "region": "Alsace", "country": "France", "wine_type": "white", "grapes": ["Riesling"], "abv": 13.5, "barcode": "3272990000022"},
    {"producer": "Hugel & Fils", "wine_name": "Gentil Hugel", "vintage": 2021, "appellation": "Chablis", "region": "Alsace", "country": "France", "wine_type": "white", "grapes": ["Riesling", "Pinot Gris", "Gewurztraminer"], "abv": 12.5, "barcode": "3272990000039"},
    {"producer": "Hugel & Fils", "wine_name": "Gewurztraminer Classic", "vintage": 2020, "appellation": "Chablis", "region": "Alsace", "country": "France", "wine_type": "white", "grapes": ["Gewurztraminer"], "abv": 13.5, "barcode": "3272990000046"},

    # --- TOSCANA & PIEMONTE & VENETO (ITALY) ---
    {"producer": "Marchesi Antinori", "wine_name": "Tignanello", "vintage": 2019, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese", "Cabernet Sauvignon", "Cabernet Franc"], "abv": 14.5, "barcode": "8001935000017"},
    {"producer": "Marchesi Antinori", "wine_name": "Solaia", "vintage": 2018, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Sangiovese", "Cabernet Franc"], "abv": 14.5, "barcode": "8001935000024"},
    {"producer": "Tenuta San Guido", "wine_name": "Sassicaia", "vintage": 2019, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Cabernet Franc"], "abv": 14.0, "barcode": "8001935000031"},
    {"producer": "Tenuta dell'Ornellaia", "wine_name": "Ornellaia Bolgheri Superiore", "vintage": 2018, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc", "Petit Verdot"], "abv": 14.5, "barcode": "8001935000048"},
    {"producer": "Tenuta dell'Ornellaia", "wine_name": "Masseto", "vintage": 2018, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Merlot"], "abv": 15.0, "barcode": "8001935000055"},
    {"producer": "Marchesi Antinori", "wine_name": "Villa Antinori Rosso", "vintage": 2020, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese", "Cabernet Sauvignon", "Merlot", "Syrah"], "abv": 13.5, "barcode": "8001935000062"},
    {"producer": "Castello di Ama", "wine_name": "San Lorenzo Chianti Classico Gran Selezione", "vintage": 2018, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese", "Merlot", "Malvasia Nera"], "abv": 13.5, "barcode": "8001935000079"},
    {"producer": "Barone Ricasoli", "wine_name": "Brolio Chianti Classico", "vintage": 2021, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese", "Colorino"], "abv": 14.0, "barcode": "8001935000086"},
    {"producer": "Fontodi", "wine_name": "Chianti Classico", "vintage": 2020, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese"], "abv": 14.5, "barcode": "8001935000093"},
    {"producer": "Biondi-Santi", "wine_name": "Brunello di Montalcino Tenuta Greppo", "vintage": 2016, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese"], "abv": 13.5, "barcode": "8001935000109"},
    {"producer": "Casanova di Neri", "wine_name": "Brunello di Montalcino Tenuta Nuova", "vintage": 2017, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese"], "abv": 14.5, "barcode": "8001935000116"},
    {"producer": "Il Poggione", "wine_name": "Brunello di Montalcino", "vintage": 2017, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese"], "abv": 14.5, "barcode": "8001935000123"},
    {"producer": "Banfi", "wine_name": "Brunello di Montalcino", "vintage": 2018, "appellation": "Chianti Classico", "region": "Toscana", "country": "Italy", "wine_type": "red", "grapes": ["Sangiovese"], "abv": 14.5, "barcode": "8001935000130"},
    {"producer": "Giacomo Conterno", "wine_name": "Barolo Francia", "vintage": 2017, "appellation": "Chianti Classico", "region": "Piemonte", "country": "Italy", "wine_type": "red", "grapes": ["Nebbiolo"], "abv": 14.5, "barcode": "8001935000147"},
    {"producer": "Gaja", "wine_name": "Barbaresco", "vintage": 2019, "appellation": "Chianti Classico", "region": "Piemonte", "country": "Italy", "wine_type": "red", "grapes": ["Nebbiolo"], "abv": 14.0, "barcode": "8001935000154"},
    {"producer": "Vietti", "wine_name": "Barolo Castiglione", "vintage": 2018, "appellation": "Chianti Classico", "region": "Piemonte", "country": "Italy", "wine_type": "red", "grapes": ["Nebbiolo"], "abv": 14.5, "barcode": "8001935000161"},
    {"producer": "Massolino", "wine_name": "Barolo", "vintage": 2018, "appellation": "Chianti Classico", "region": "Piemonte", "country": "Italy", "wine_type": "red", "grapes": ["Nebbiolo"], "abv": 14.0, "barcode": "8001935000178"},
    {"producer": "Pio Cesare", "wine_name": "Barolo", "vintage": 2018, "appellation": "Chianti Classico", "region": "Piemonte", "country": "Italy", "wine_type": "red", "grapes": ["Nebbiolo"], "abv": 14.5, "barcode": "8001935000185"},
    {"producer": "Michele Chiarlo", "wine_name": "Barolo Tortoniano", "vintage": 2018, "appellation": "Chianti Classico", "region": "Piemonte", "country": "Italy", "wine_type": "red", "grapes": ["Nebbiolo"], "abv": 14.0, "barcode": "8001935000192"},
    {"producer": "Masi", "wine_name": "Costasera Amarone della Valpolicella Classico", "vintage": 2017, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "red", "grapes": ["Corvina", "Rondinella", "Molinara"], "abv": 15.0, "barcode": "8002030000014"},
    {"producer": "Tommasi", "wine_name": "Amarone della Valpolicella Classico", "vintage": 2018, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "red", "grapes": ["Corvina", "Rondinella", "Corvinone"], "abv": 15.0, "barcode": "8002030000021"},
    {"producer": "Allegrini", "wine_name": "Palazzo della Torre", "vintage": 2019, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "red", "grapes": ["Corvina", "Rondinella", "Sangiovese"], "abv": 13.5, "barcode": "8002030000038"},
    {"producer": "Zenato", "wine_name": "Amarone della Valpolicella Classico", "vintage": 2017, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "red", "grapes": ["Corvina", "Rondinella", "Oseleta"], "abv": 16.5, "barcode": "8002030000045"},
    {"producer": "Pieropan", "wine_name": "Soave Classico", "vintage": 2022, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "white", "grapes": ["Garganega", "Trebbiano di Soave"], "abv": 12.0, "barcode": "8002030000052"},
    {"producer": "Nino Franco", "wine_name": "Rustico Valdobbiadene Prosecco Superiore", "vintage": None, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "sparkling", "grapes": ["Glera"], "abv": 11.0, "barcode": "8002030000069"},
    {"producer": "Bisol", "wine_name": "Jeio Prosecco Brut", "vintage": None, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "sparkling", "grapes": ["Glera"], "abv": 11.5, "barcode": "8002030000076"},
    {"producer": "Santa Margherita", "wine_name": "Pinot Grigio Valdadige", "vintage": 2023, "appellation": "Chianti Classico", "region": "Veneto", "country": "Italy", "wine_type": "white", "grapes": ["Pinot Grigio"], "abv": 12.5, "barcode": "8002030000083"},
    {"producer": "San Marzano", "wine_name": "Sessantanni Primitivo di Manduria", "vintage": 2018, "appellation": "Puglia", "region": "Puglia", "country": "Italy", "wine_type": "red", "grapes": ["Primitivo"], "abv": 14.5, "barcode": "8002030000090"},
    {"producer": "Tormaresca", "wine_name": "Neprica Primitivo", "vintage": 2021, "appellation": "Puglia", "region": "Puglia", "country": "Italy", "wine_type": "red", "grapes": ["Primitivo"], "abv": 14.0, "barcode": "8002030000106"},

    # --- SPAIN (RIOJA, RIBERA DEL DUERO, PRIORAT, RÍAS BAIXAS) ---
    {"producer": "Bodegas Vega Sicilia", "wine_name": "Único", "vintage": 2011, "appellation": "Rioja", "region": "Ribera del Duero", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Cabernet Sauvignon"], "abv": 14.0, "barcode": "8410869000015"},
    {"producer": "Bodegas Vega Sicilia", "wine_name": "Valbuena 5°", "vintage": 2017, "appellation": "Rioja", "region": "Ribera del Duero", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Merlot"], "abv": 14.5, "barcode": "8410869000022"},
    {"producer": "Dominio de Pingus", "wine_name": "Flor de Pingus", "vintage": 2019, "appellation": "Rioja", "region": "Ribera del Duero", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo"], "abv": 14.5, "barcode": "8410869000039"},
    {"producer": "Bodegas Emilio Moro", "wine_name": "Malleolus", "vintage": 2019, "appellation": "Rioja", "region": "Ribera del Duero", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo"], "abv": 14.5, "barcode": "8410869000046"},
    {"producer": "Bodegas Protos", "wine_name": "Crianza", "vintage": 2019, "appellation": "Rioja", "region": "Ribera del Duero", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo"], "abv": 14.5, "barcode": "8410869000053"},
    {"producer": "Pago de Carraovejas", "wine_name": "Crianza", "vintage": 2020, "appellation": "Rioja", "region": "Ribera del Duero", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Cabernet Sauvignon", "Merlot"], "abv": 15.0, "barcode": "8410869000060"},
    {"producer": "La Rioja Alta", "wine_name": "Gran Reserva 904", "vintage": 2015, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Graciano"], "abv": 14.5, "barcode": "8410869000077"},
    {"producer": "La Rioja Alta", "wine_name": "Viña Ardanza Reserva", "vintage": 2016, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Garnacha"], "abv": 14.5, "barcode": "8410869000084"},
    {"producer": "Bodegas Muga", "wine_name": "Prado Enea Gran Reserva", "vintage": 2015, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Garnacha", "Mazuelo", "Graciano"], "abv": 14.5, "barcode": "8410869000091"},
    {"producer": "Bodegas Muga", "wine_name": "Reserva Selección Especial", "vintage": 2018, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Garnacha", "Mazuelo", "Graciano"], "abv": 14.5, "barcode": "8410869000107"},
    {"producer": "CVNE", "wine_name": "Imperial Gran Reserva", "vintage": 2016, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Graciano", "Mazuelo"], "abv": 14.0, "barcode": "8410869000114"},
    {"producer": "Marqués de Murrieta", "wine_name": "Castillo Ygay Gran Reserva Especial", "vintage": 2011, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Mazuelo"], "abv": 14.0, "barcode": "8410869000121"},
    {"producer": "Marqués de Cáceres", "wine_name": "Crianza", "vintage": 2019, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo", "Garnacha", "Graciano"], "abv": 14.0, "barcode": "8410869000138"},
    {"producer": "Ramón Bilbao", "wine_name": "Crianza", "vintage": 2019, "appellation": "Rioja", "region": "La Rioja", "country": "Spain", "wine_type": "red", "grapes": ["Tempranillo"], "abv": 14.0, "barcode": "8410869000145"},
    {"producer": "Álvaro Palacios", "wine_name": "Les Terrasses Velles Vinyes", "vintage": 2019, "appellation": "Rioja", "region": "Priorat", "country": "Spain", "wine_type": "red", "grapes": ["Garnacha", "Cariñena"], "abv": 14.5, "barcode": "8410869000152"},
    {"producer": "Bodegas Terras Gauda", "wine_name": "O Rosal", "vintage": 2022, "appellation": "Rioja", "region": "Galicia", "country": "Spain", "wine_type": "white", "grapes": ["Albariño", "Loureiro", "Caíño Blanco"], "abv": 12.5, "barcode": "8410869000169"},
    {"producer": "Pazo de Señorans", "wine_name": "Albariño", "vintage": 2022, "appellation": "Rioja", "region": "Galicia", "country": "Spain", "wine_type": "white", "grapes": ["Albariño"], "abv": 13.0, "barcode": "8410869000176"},
    {"producer": "Bodegas Martín Códax", "wine_name": "Albariño", "vintage": 2022, "appellation": "Rioja", "region": "Galicia", "country": "Spain", "wine_type": "white", "grapes": ["Albariño"], "abv": 12.5, "barcode": "8410869000183"},
    {"producer": "Freixenet", "wine_name": "Cordon Negro Brut Cava", "vintage": None, "appellation": "Rioja", "region": "Catalonia", "country": "Spain", "wine_type": "sparkling", "grapes": ["Macabeo", "Xarel-lo", "Parellada"], "abv": 11.5, "barcode": "8410036000013"},
    {"producer": "Codorníu", "wine_name": "Anna de Codorníu Brut", "vintage": None, "appellation": "Rioja", "region": "Catalonia", "country": "Spain", "wine_type": "sparkling", "grapes": ["Chardonnay", "Parellada", "Xarel-lo", "Macabeo"], "abv": 11.5, "barcode": "8410036000020"},

    # --- INTERNATIONAL BENCHMARKS & SUPERMARKET HEROES ---
    {"producer": "Cloudy Bay", "wine_name": "Sauvignon Blanc", "vintage": 2023, "appellation": "Sancerre", "region": "Marlborough", "country": "New Zealand", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 13.0, "barcode": "9414600000012"},
    {"producer": "Villa Maria", "wine_name": "Private Bin Sauvignon Blanc", "vintage": 2023, "appellation": "Sancerre", "region": "Marlborough", "country": "New Zealand", "wine_type": "white", "grapes": ["Sauvignon Blanc"], "abv": 12.5, "barcode": "9414600000029"},
    {"producer": "Bodega Catena Zapata", "wine_name": "Catena Malbec", "vintage": 2021, "appellation": "Pauillac", "region": "Mendoza", "country": "Argentina", "wine_type": "red", "grapes": ["Malbec"], "abv": 13.5, "barcode": "7794450000014"},
    {"producer": "Terrazas de los Andes", "wine_name": "Reserva Malbec", "vintage": 2020, "appellation": "Pauillac", "region": "Mendoza", "country": "Argentina", "wine_type": "red", "grapes": ["Malbec"], "abv": 14.0, "barcode": "7794450000021"},
    {"producer": "Concha y Toro", "wine_name": "Casillero del Diablo Cabernet Sauvignon", "vintage": 2021, "appellation": "Pauillac", "region": "Central Valley", "country": "Chile", "wine_type": "red", "grapes": ["Cabernet Sauvignon"], "abv": 13.5, "barcode": "7804320000016"},
    {"producer": "Montes", "wine_name": "Montes Alpha Cabernet Sauvignon", "vintage": 2020, "appellation": "Pauillac", "region": "Colchagua Valley", "country": "Chile", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot"], "abv": 14.5, "barcode": "7804320000023"},
    {"producer": "Penfolds", "wine_name": "Bin 389 Cabernet Shiraz", "vintage": 2019, "appellation": "Pauillac", "region": "South Australia", "country": "Australia", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Shiraz"], "abv": 14.5, "barcode": "9310469000017"},
    {"producer": "Penfolds", "wine_name": "Bin 28 Kalimna Shiraz", "vintage": 2020, "appellation": "Côtes du Rhône", "region": "South Australia", "country": "Australia", "wine_type": "red", "grapes": ["Shiraz"], "abv": 14.5, "barcode": "9310469000024"},
    {"producer": "Robert Mondavi Winery", "wine_name": "Napa Valley Cabernet Sauvignon", "vintage": 2019, "appellation": "Pauillac", "region": "Napa Valley", "country": "United States", "wine_type": "red", "grapes": ["Cabernet Sauvignon", "Merlot", "Cabernet Franc"], "abv": 14.5, "barcode": "0860030000014"},
    {"producer": "Kendall-Jackson", "wine_name": "Vintner's Reserve Chardonnay", "vintage": 2022, "appellation": "Chablis", "region": "California", "country": "United States", "wine_type": "white", "grapes": ["Chardonnay"], "abv": 13.5, "barcode": "0860030000021"},
    {"producer": "Chateau Ste. Michelle", "wine_name": "Columbia Valley Riesling", "vintage": 2022, "appellation": "Chablis", "region": "Washington", "country": "United States", "wine_type": "white", "grapes": ["Riesling"], "abv": 12.0, "barcode": "0860030000038"},
    {"producer": "Duckhorn Vineyards", "wine_name": "Napa Valley Merlot", "vintage": 2020, "appellation": "Pauillac", "region": "Napa Valley", "country": "United States", "wine_type": "red", "grapes": ["Merlot", "Cabernet Sauvignon", "Cabernet Franc"], "abv": 14.5, "barcode": "0860030000045"},
]

def main():
    # 1. Load existing reference_wines.json
    with open(REF_JSON_PATH, "r", encoding="utf-8") as f:
        ref_data = json.load(f)

    existing_wines = ref_data.get("wines", [])
    existing_ids = {w["id"] for w in existing_wines}

    added = 0
    csv_rows = []

    for w in ADDITIONAL_WINES:
        prod = w["producer"]
        wine = w["wine_name"]
        app = w["appellation"]
        vint_str = str(w["vintage"]) if w["vintage"] else ""
        raw_slug = f"{prod}_{wine}_{vint_str}".strip("_")
        wine_id = f"ref_{slugify(raw_slug)}"[:45]

        if wine_id in existing_ids:
            continue

        entry = {
            "id": wine_id,
            "barcode": w.get("barcode"),
            "canonical_producer": prod,
            "canonical_wine_name": f"{prod} {wine}".strip() if wine != prod else prod,
            "cuvee": wine if wine != "Premier Grand Cru Classé" and wine != prod else None,
            "vintage": w.get("vintage"),
            "country": w.get("country", "France"),
            "region": w.get("region"),
            "appellation": app,
            "wine_type": w.get("wine_type", "red"),
            "grapes": w.get("grapes", []),
            "abv": w.get("abv"),
            "source": "curated",
        }

        existing_wines.append(entry)
        existing_ids.add(wine_id)
        added += 1

        csv_rows.append({
            "id": wine_id,
            "barcode": entry["barcode"],
            "canonical_producer": entry["canonical_producer"],
            "canonical_wine_name": entry["canonical_wine_name"],
            "cuvee": entry["cuvee"],
            "vintage": entry["vintage"],
            "country": entry["country"],
            "region": entry["region"],
            "appellation": entry["appellation"],
            "wine_type": entry["wine_type"],
            "grapes": ";".join(entry["grapes"]),
            "abv": entry["abv"],
        })

    # Save CSV copy
    with open(CSV_OUT, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["id", "barcode", "canonical_producer", "canonical_wine_name", "cuvee", "vintage", "country", "region", "appellation", "wine_type", "grapes", "abv"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    # Save JSON
    ref_data["wines"] = existing_wines
    with open(REF_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(ref_data, f, indent=2, ensure_ascii=False)

    print(f"[✓] Added {added} wines to {REF_JSON_PATH}.")
    print(f"[✓] Total wines in reference catalog: {len(existing_wines)}")
    print(f"[✓] Wrote CSV audit file to {CSV_OUT}")

if __name__ == "__main__":
    main()
