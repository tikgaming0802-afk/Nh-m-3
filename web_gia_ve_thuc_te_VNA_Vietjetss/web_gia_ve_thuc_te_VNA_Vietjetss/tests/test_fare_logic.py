import unittest
from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fare_logic import load_csv, normalize_real, distinct_offers, matched_checkout, price_number, data_to_excel_bytes

class FareLogicTest(unittest.TestCase):
    def test_real_csv(self):
        df, report = normalize_real(load_csv(Path(__file__).resolve().parents[1]/'real_data'/'official_published_prices.csv'),expected_type='ADVERTISED_FROM')
        self.assertEqual(len(df),23)
        self.assertEqual(int((df.airline=='Vietnam Airlines').sum()),4)
        self.assertEqual(int((df.airline=='Vietjet Air').sum()),19)
        self.assertEqual(report['invalid_rows'],0)
        self.assertEqual(len(distinct_offers(pd.concat([df,df.iloc[:2]],ignore_index=True))),23)
    def test_price_parsing(self):
        self.assertEqual(price_number('1.250.000'),1250000)
        self.assertEqual(price_number('1,250,000'),1250000)
        self.assertEqual(price_number('1250000'),1250000)
        self.assertEqual(price_number('1250000.0'),1250000)
        self.assertIsNone(price_number('1.25 USD'))
    def test_checkout_paired(self):
        d=pd.DataFrame([
            {'airline':'Vietnam Airlines','origin':'SGN','destination':'HAN','departure_date':'2026-12-15','price_type':'FINAL_CHECKOUT','price_vnd':'1900000','checked_baggage_kg':'20'},
            {'airline':'Vietjet Air','origin':'SGN','destination':'HAN','departure_date':'2026-12-15','price_type':'FINAL_CHECKOUT','price_vnd':'1250000','checked_baggage_kg':'20'},
        ])
        df,rep=normalize_real(d,expected_type='FINAL_CHECKOUT')
        joined=matched_checkout(df)
        self.assertEqual(len(joined),1)
        self.assertEqual(int(joined.iloc[0]['difference_vna_minus_vietjet_vnd']),650000)
        self.assertGreater(len(data_to_excel_bytes({'DATA':df})),3000)

if __name__=='__main__':unittest.main()
