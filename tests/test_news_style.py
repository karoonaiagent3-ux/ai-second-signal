"""News-desk specs: examples and every spec with a "news" block must pass the checker; bad specs must not.
Run: python tests/test_news_style.py"""
import copy, glob, json, os, sys, tempfile
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import news_reel as N

GOOD = f"{ROOT}/docs/examples/news_desk/spec_bank.json"


def problems(change):
    d = copy.deepcopy(json.load(open(GOOD))); change(d)
    with tempfile.TemporaryDirectory() as t:
        json.dump(d, open(f"{t}/s.json", "w")); return N.check(f"{t}/s.json")


def test_real_specs():
    for f in glob.glob(f"{ROOT}/docs/examples/news_desk/*.json") + [f for f in glob.glob(f"{ROOT}/specs/*.json") if "news" in json.load(open(f))]:
        assert N.check(f) == [], (f, N.check(f))


def test_bad_specs():
    assert problems(lambda d: None) == []
    assert problems(lambda d: d["news"]["shots"].pop())
    assert problems(lambda d: d["news"]["shots"][0].update(images=["no_such_picture"]))
    assert problems(lambda d: d["news"]["shots"][0].update(images=["bank"]))  # same picture twice in a row
    assert problems(lambda d: d["news"]["shots"][0].update(head=["x" * 33, "y"]))
    assert problems(lambda d: d["news"]["shots"][0].update(card=["x" * 23, "y"]))


def test_captions_fit():
    for f in glob.glob(f"{ROOT}/docs/examples/news_desk/*.json"):
        rows = [[[0, 0, w] for w in l.split()] for l in json.load(open(f))["lines"]]
        caps = N.captions(rows)
        assert [w[2] for c in caps for w in c] == [w[2] for r in rows for w in r]
        assert max(len(" ".join(w[2] for w in c)) for c in caps) <= 40


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
