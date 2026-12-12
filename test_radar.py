import datetime as dt
import unittest
from market import alerts, classify, thresholds


class RadarTests(unittest.TestCase):
    def test_boundaries(self):
        for capture, expected in [
            (-.01, "prejuizo"), (None, "acompanhamento"),
            (.64999, "acompanhamento"), (.65, "radar"), (.74999, "radar"),
            (.75, "pre_meta"), (.79999, "pre_meta"), (.80, "meta"), (1, "meta")
        ]:
            net = 1000 + (capture or 0)*200
            result = classify({}, capture, 1000, net, 1200 if capture is not None else 1000)
            self.assertEqual(result["kind"], expected)
        self.assertEqual(classify({}, None, 1000, 950, 900)["kind"], "prejuizo")
        self.assertIsNone(classify({}, None, 1000, 950, 900)["distance_pp"])

    def test_custom(self):
        lot = dict(radar=40, pre_meta=55, target=60)
        self.assertEqual(classify(lot, .55, 1000, 1110, 1200)["kind"], "pre_meta")
        self.assertEqual(thresholds(dict(target=64)), (52, 60, 64))
        self.assertEqual(thresholds(dict(target=0)), (0, 0, 0))
        self.assertEqual(classify(dict(target=0), 0, 1000, 1000, 1200)["kind"], "meta")
        for a, b in [(0, 50), (50, 40), (50, 50), (65, 101)]:
            with self.assertRaises(ValueError):
                thresholds(dict(radar=a, pre_meta=b))

    def test_distances(self):
        result = classify({}, .68, 1000, 1136, 1200)
        self.assertEqual((result["distance_pp"],result["distance_brl"]), (12, 24))
        result = classify({}, .9, 1000, 1180, 1200)
        self.assertEqual((result["distance_pp"],result["distance_brl"]), (0, 0))

    def test_legacy_and_custom_lots(self):
        today = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()
        end = (today + dt.timedelta(days=365)).isoformat()
        lot = dict(id='a', name='Teste', marketName='Teste', end=end, amount=1000,
                   buy=(today-dt.timedelta(days=365)).isoformat(), rate=10,
                   quantity=1, purchasePU=1000, target=80)
        quote = dict(name='Teste',end=end,date=today.isoformat(),basis='fixed',pu=1150)
        market = dict(quotes=[quote],updated='sample',error=None)
        a,b = alerts(dict(lots=[lot,dict(lot,id='b',radar=45,pre_meta=50)]),market)
        self.assertEqual([a['kind'],b['kind']],['radar','pre_meta'])
        for key in ('capture','net_estimate','maturity_estimate','quote_date','days_remaining','ir','estimated','updated','error'):
            self.assertEqual(a[key],b[key])
        self.assertEqual(a['id'], 'a:'+today.isoformat()+':radar')
        quote['coupon']=True
        self.assertFalse(alerts(dict(lots=[lot]),market))
