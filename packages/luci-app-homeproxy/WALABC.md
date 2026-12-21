# homeproxy-w（walabc/homeproxy-w）— 独立维护说明

本仓库由 walabc 独立维护，**已与上游 `immortalwrt/homeproxy` 断开**，不再合并上游提交。
基线：上游 `fadaa67`（2026-10-02）。

在 IPQ6000 / RTL9617C + ImmortalWrt 25.12 + sing-box 1.12.25 ~ 1.14.9 上实测过的修复与改进：

## 与上游的差异

| 提交 | 内容 | 说明 |
|---|---|---|
| `fix(init): apply DNS hijack only after sing-box is listening` | 启动顺序 | 原逻辑在 procd 拉起 core 之前就把 dnsmasq 指向 127.0.0.1:5333；core 起不来会整网断 DNS。改为后台 waiter 等端口就绪后再接管；失败不动 dnsmasq。 |
| `fix(subscription): honour hysteria2 port hopping (mport)` | 订阅解析 | 机场 hy2 链接里的 `mport=50000-53000` 之前被丢弃，节点只连固定端口 → 超时。现转成 sing-box 的 `server_ports: ["50000:53000"]`。 |
| `fix(subscription): honour allow_insecure while fetching subscriptions` | 订阅抓取 | `allow_insecure` 原来只作用于节点 TLS；面板用 IP + 不匹配证书时订阅根本拉不下来。现传给 wGET（`--no-check-certificate`）。 |
| `feat(ruleset): ship local geo rule-sets and prefer them at start-up` | 规则集 | 三个 `.srs` 随包附带；存在则用本地 `type: local`，否则回退远程；ujail 里挂载 `$HP_DIR/ruleset/`。 |
| `fix(subscription): skip TLS verification for hysteria2 nodes` | hy2 证书 | 服务端证书只有 CN 无 SAN，sing-box 校验必失败；homeproxy 不支持 pinning，hy2 一律 `tls_insecure=1`。 |
| `fix(generate_client): hoist ruleset_spec out of block scope` | 配置生成 | `ruleset_spec()` 原定义在 `if (routing_mode !== 'custom') { … }` 块内，ucode 函数块作用域导致调用处 `access to undeclared variable ruleset_spec`；移到文件顶层。 |
| `feat(dns): migrate DNS rules to sing-box 1.14 response-matching syntax` | DNS 规则 | 1.14 起 DNS 规则动作的 `strategy` 弃用（1.16 移除），且与 1.14 新特性同用时直接判致命；地址过滤字段（`geoip-cn`）须改为 `evaluate` + `match_response`。删掉规则里的 `strategy`（CN DNS 偏好交给顶层 `dns.strategy`）；原 `logical(not geosite-noncn, geoip-cn)` 规则改为 `geosite-cn→china-dns`、`geosite-noncn→main-dns`、`evaluate(china-dns)`、`match_response geoip-cn→china-dns`。1.14.3 实测通过。 |

## 分支

- `main` — 当前维护分支（上述全部修复与迁移）
- 上游基线：`fadaa67`（2026-10-02），不再同步

## 与上游的关系

独立维护，不跟踪上游；上游改动如需引入请人工挑选后提交。
