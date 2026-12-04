"""B12 local routing contracts and minimal upstream samples, not an iPhone engine."""
import unittest
from test_apple_relay_routing import read_rules, replay_local


DOMAINS = ("csdn.com", "csdn.net")
ADDITIONS = tuple(f"DOMAIN-SUFFIX,{d},DIRECT" for d in DOMAINS)
CONFIGS = ("shadowrocket.conf", "rules.yaml")
BYTE_DANCE_URL = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/ByteDance/ByteDance.list"
# Three relevant suffixes from the 2026-12-04 GET; deliberately not a full remote set.
BYTE_DANCE_SAMPLE = ("xitu.io", "juejin.im", "byteimg.com")


class DeveloperRoutingTests(unittest.TestCase):
    def test_csdn_exact_subdomains_and_geoip_independence_in_both_configs(self):
        for config in CONFIGS:
            rules = read_rules(config)
            for domain, addition in zip(DOMAINS, ADDITIONS):
                self.assertEqual(rules.count(addition), 1)
                for fallback in ("GEOIP,CN,DIRECT", "DOMAIN-SUFFIX,cn,DIRECT", "FINAL,PROXY"):
                    self.assertLess(rules.index(addition), rules.index(fallback))
                for host in (domain, "www." + domain, "api.media." + domain):
                    for cn_ip in (False, True):
                        with self.subTest(config=config, host=host, cn_ip=cn_ip):
                            self.assertEqual(replay_local(host, rules, cn_ip=cn_ip), "DIRECT")

    def test_removal_reproduces_the_previous_conditional_fallback(self):
        for config in CONFIGS:
            rules = [r for r in read_rules(config) if r not in ADDITIONS]
            for domain in DOMAINS:
                self.assertEqual(replay_local(domain, rules, cn_ip=False), "PROXY")
                self.assertEqual(replay_local(domain, rules, cn_ip=True), "DIRECT")

    def test_juejin_uses_existing_bytedance_sample_without_duplicate_rules(self):
        hosts = ["b-gold-cdn.xitu.io", "mirror-gold-cdn.xitu.io", "juejin.im"]
        hosts += [f"p{i}-juejin.byteimg.com" for i in range(1, 10)]
        for config in CONFIGS:
            rules = read_rules(config)
            target = "RULE-SET," + BYTE_DANCE_URL + ",DIRECT"
            self.assertEqual(rules.count(target), 1)
            expanded = []
            for rule in rules:
                expanded.extend([f"DOMAIN-SUFFIX,{d},DIRECT" for d in BYTE_DANCE_SAMPLE]
                                if rule == target else [rule])
            for host in hosts:
                for sample in (host, "sub." + host):
                    self.assertEqual(replay_local(sample, expanded, cn_ip=False), "DIRECT")
            for host in ("juejin.cn", "www.juejin.cn", "csdnimg.cn"):
                self.assertEqual(replay_local(host, rules, cn_ip=False), "DIRECT")
            self.assertFalse(any("/JueJin/" in rule or "/CSDN/" in rule for rule in rules))

    def test_lookalikes_other_associated_services_and_foreign_exceptions_are_unchanged(self):
        hosts = [h for d in DOMAINS for h in ("not" + d, d + ".example.org")]
        hosts += ["codechina.net", "gitcode.com", "gitcode.net", "iteye.com", "csto.com",
                  "larksuite.com", "larksuitecdn.com", "www.iq.com", "wetv.vip",
                  "apple-relay.apple.com", "apple-relay.fastly-edge.com", "www.github.com"]
        for config in CONFIGS:
            rules = read_rules(config)
            before = [r for r in rules if r not in ADDITIONS]
            for host in hosts:
                for cn_ip in (False, True):
                    with self.subTest(config=config, host=host, cn_ip=cn_ip):
                        self.assertEqual(replay_local(host, rules, cn_ip=cn_ip),
                                         replay_local(host, before, cn_ip=cn_ip))

    def test_configs_synchronized_no_company_sets_or_ip_expansion(self):
        native, legacy = (read_rules(c) for c in CONFIGS)
        self.assertEqual(native, legacy)
        self.assertFalse(any(rule.startswith(("IP-CIDR,", "IP-CIDR6,")) for rule in native))
        self.assertFalse(any("/JueJin/" in rule or "/CSDN/" in rule for rule in native))
