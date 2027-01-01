# Loon DNS 分流

默认使用 Cloudflare DoH。国内名单中的域名和子域名交给阿里 DoH，其余域名沿用默认解析器。推荐高频精简版。轻量版订阅地址不变，按需切换。

## 订阅

[查看主配置片段](Loon-DNS.conf)。请按段合并，并将 `PROXY` 换成已有策略组名。请勿用这份片段覆盖整份配置。已有对应条目时只更新该行。

```ini
[General]
ip-mode = dual
doh-server = https://cloudflare-dns.com/dns-query

[Rule]
DOMAIN,dns.alidns.com,DIRECT
DOMAIN,cloudflare-dns.com,PROXY

[Plugin]
https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-DNS-Compact.lpx,tag=国内高频阿里DoH,enabled=true
```

将上面两条规则放在其他可能匹配这两个域名的规则之前，并确认加密 DNS 遵循分流规则。请先测试 Cloudflare 连通性与实际出口，再决定是否关闭查询回落和包含系统 DNS 地址。关闭回落后，上游故障可能导致解析失败。

## 插件选择

| 插件 | 作用 |
| --- | --- |
| [国内高频精简版](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-DNS-Compact.lpx) | 推荐。约 313 KB，覆盖 2,805 个域名及其子域名，另含 .cn、.中国、.中國。 |
| [国内轻量版](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-AliDNS.lpx) | 约 40 KB，适合优先控制体积的场景。与高频精简版二选一。 |
| [国际域名例外](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/DNS-Exception.lpx) | 可选。显式指定 68 个国际服务域名及其子域名使用 Cloudflare。默认已用 CF 时可关闭。 |
| [局域网例外](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/LAN-DNS.lpx) | 可选。将 *.lan、home.arpa 及其子域名交给系统 DNS。仅建议在可信网络按需启用，不会自动识别 Wi-Fi。 |

插件仅包含 Host 映射。分类依据是域名名单，未收录的国内站点也可能走默认解析器。应用内置 DNS 或远端代理自行解析的查询可能不经过这些映射。

## 更新与来源

[GitHub Actions](../.github/workflows/update-loon-china-alidns.yml) 计划每天 03:17（UTC+8）下载 [dnsmasq-china-list](https://github.com/felixonmars/dnsmasq-china-list) 的公开加速名单。[生成脚本](../scripts/update_china_alidns.py) 将精选域名与上游取交集，保留中国域名后缀，通过校验后更新轻量版。可以在 Actions 页面手动运行。

高频精简版是 2027-01-02 的静态快照。以国内加速名单为基础，结合 [V2Fly 分类](https://github.com/v2fly/domain-list-community)、[Tranco](https://tranco-list.eu/) 与 [Cisco Umbrella](https://s3-us-west-1.amazonaws.com/umbrella-static/index.html) 的公开热度数据，补充常用 App 的配套域名。公开排行不能代表个人使用频率。国际与局域网例外也是静态文件。参见[上游许可](LICENSE-dnsmasq-china-list.txt)。

旧的 12 MB 版本已下线。迁移时先停用旧订阅，再添加高频精简版。默认的 Cloudflare 解析器能处理名单外的域名。App 内的系统 DNS 与回落开关也会影响最终解析结果。
