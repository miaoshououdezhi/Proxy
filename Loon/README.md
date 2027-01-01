# Loon DNS 分流

默认使用 Cloudflare DoH。国内名单中的域名和子域名交给阿里 DoH，其余域名沿用默认解析器。已订阅 `China-AliDNS.lpx` 的用户直接更新插件即可，原地址不变。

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
https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-AliDNS.lpx,tag=国内域名阿里DoH,enabled=true
```

将上面两条规则放在其他可能匹配这两个域名的规则之前，并确认加密 DNS 遵循分流规则。请先测试 Cloudflare 连通性与实际出口，再决定是否关闭查询回落和包含系统 DNS 地址。关闭回落后，上游故障可能导致解析失败。

## 插件选择

| 插件 | 作用 |
| --- | --- |
| [国内轻量版](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-AliDNS.lpx) | 推荐。约 40 KB，覆盖 .cn、.中国、.中國 及精选常用服务。 |
| [国内扩展版](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-DNS-Extended.lpx) | 约 12 MB，215,181 条映射。替换轻量版使用，不要同时启用。低内存设备慎用。 |
| [国际域名例外](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/DNS-Exception.lpx) | 可选。显式指定 31 个域名及其子域名使用 Cloudflare。默认已是 CF 时通常可省略。 |
| [局域网例外](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/LAN-DNS.lpx) | 可选。将 *.lan、home.arpa 及其子域名交给系统 DNS。仅建议在可信网络按需启用，不会自动识别 Wi-Fi。 |

插件仅包含 Host 映射。分类依据是域名名单，未收录的国内站点也可能走默认解析器。应用内置 DNS 或远端代理自行解析的查询可能不经过这些映射。

## 更新与来源

[GitHub Actions](../.github/workflows/update-loon-china-alidns.yml) 计划每天 03:17（UTC+8）下载 [dnsmasq-china-list](https://github.com/felixonmars/dnsmasq-china-list) 的公开加速名单。[生成脚本](../scripts/update_china_alidns.py) 将精选域名与上游取交集，保留中国域名后缀，通过校验后更新轻量版。可以在 Actions 页面手动运行。

扩展版是 2027-01-01 的筛选快照，排除了部分宽泛后缀、国际服务和解析器自身的域名。扩展版与两个可选插件均为静态文件。参见[上游许可](LICENSE-dnsmasq-china-list.txt)。
