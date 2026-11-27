import math
import unittest
import calculations as c

class FinancialCalculationsTest(unittest.TestCase):
    def test_black_scholes_call_put_and_parity(self):
        result=c.black_scholes(spot=100,strike=100,days=365,volatility=.2,rate=.05,dividend_yield=0)
        self.assertAlmostEqual(result['call'],10.450583572185565,places=9)
        self.assertAlmostEqual(result['put'],5.573526022256971,places=9)
        self.assertAlmostEqual(result['call']-result['put'],100-100*math.exp(-.05),places=10)
    def test_iv_roundtrip(self):
        inp=dict(spot=100,strike=95,days=48,volatility=.33,rate=.043,dividend_yield=.017)
        priced=c.black_scholes(**inp)
        for kind in ('call','put'):
            value=c.implied_volatility(market_price=priced[kind],option_type=kind,
                **{k:v for k,v in inp.items() if k!='volatility'})
            self.assertAlmostEqual(value['volatility'],inp['volatility'],places=9)
    def test_iv_bad_bounds(self):
        with self.assertRaises(c.CalculationError):
            c.implied_volatility(market_price=150,option_type='call',spot=100,strike=90,days=20,rate=.03,dividend_yield=0)
    def test_payoff_both_sides(self):
        legs=[{'type':'call','quantity':1,'strike':100,'premium':5,'multiplier':100},
              {'type':'call','quantity':-1,'strike':120,'premium':1,'multiplier':100}]
        p=c.payoff(legs,90,130,10)
        self.assertEqual(p['net_premium_paid'],400)
        self.assertEqual([round(x['profit']) for x in p['scenarios']],[-400,-400,600,1600,1600])
    def test_npv_irr(self):
        self.assertAlmostEqual(c.npv([-100,110],.1)['value'],0,places=8)
        self.assertAlmostEqual(c.irr([-100,110])['rate'],.1,places=8)
    def test_multiple_irr_is_ambiguous(self):
        with self.assertRaisesRegex(c.CalculationError,'Multiple IRR'):
            c.irr([-100,230,-132])
    def test_covariance(self):
        out=c.sample_covariance({'A':[.01,.02,.03],'B':[.02,.04,.06]})
        self.assertAlmostEqual(out['matrix'][0][1],.0002)
        self.assertEqual(out['observations'],3)
    def test_alignment_required(self):
        with self.assertRaises(c.CalculationError):c.sample_covariance({'A':[.01,.02],'B':[.02]})
    def test_no_implicit_defaults(self):
        with self.assertRaises(c.CalculationError):
            c.calculate('black_scholes',{'spot':100,'strike':100})

if __name__=='__main__':unittest.main()
