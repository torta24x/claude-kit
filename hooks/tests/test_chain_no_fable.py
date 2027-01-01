# NOF-T1 NOF-T2 NOF-T3 - Fable swapped for Opus at effort high while ~/.claude/hooks/chain-no-fable exists.
# NOF-T1: with the flag, every role that would run on Fable must run on opus with effort high (fable refused).
# NOF-T2: with the flag, roles that were not Fable keep their model and effort rules.
# NOF-T3: with no flag, nothing changes (fable still required where the word says so).
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_chain_flow_levels import Base, TABLE, WORDS, EFFORT, FULL, desc_of


class NoFable(Base):
    def call(self, *a, **k):
        flag = k.pop("flag", True)
        orig_put = self.put

        def put(name, text):
            orig_put(name, text)
            if name == "chain-flow" and flag:
                orig_put("chain-no-fable", "opus-high\n")
        self.put = put
        try:
            return super().call(*a, **k)
        finally:
            self.put = orig_put


class TestNOFT1(NoFable):
    def test_fable_roles_need_opus_high(self):
        for i, word in enumerate(WORDS):
            for (role, rnd), row in TABLE.items():
                if row[i] != "fable":
                    continue
                with self.subTest(word=word, role=role, rnd=rnd):
                    d = desc_of(role, rnd)
                    self.passes(word, d, "opus", "high", ledger={"9": FULL})
                    self.denied("opus", word, d, "fable", None, ledger={"9": FULL})
                    self.denied("high", word, d, "opus", None, ledger={"9": FULL})


class TestNOFT2(NoFable):
    def test_other_roles_unchanged(self):
        for i, word in enumerate(WORDS):
            for (role, rnd), row in TABLE.items():
                if row[i] == "fable":
                    continue
                with self.subTest(word=word, role=role, rnd=rnd):
                    self.passes(word, desc_of(role, rnd), row[i], EFFORT.get((word, role)), ledger={"9": FULL})


class TestNOFT3(NoFable):
    def test_no_flag_keeps_fable(self):
        self.passes("advanced2", desc_of("check", 1), "fable", None, ledger={"9": FULL}, flag=False)
        self.denied("fable", "advanced2", desc_of("check", 1), "opus", "high", ledger={"9": FULL}, flag=False)


if __name__ == "__main__":
    unittest.main()
