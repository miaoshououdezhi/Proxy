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
| [国内高频精简版](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-DNS-Compact.lpx) | 推荐。约 310 KB，上限 500 KB。覆盖常用网站、App 和 CDN，另含 .cn、.中国、.中國。 |
| [国内轻量版](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/China-AliDNS.lpx) | 约 40 KB，适合优先控制体积的场景。与高频精简版二选一。 |
| [国际域名例外](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/DNS-Exception.lpx) | 可选。显式指定部分常用国际服务及其子域名使用 Cloudflare。默认已用 CF 时可关闭。 |
| [局域网例外](https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Loon/Plugins/LAN-DNS.lpx) | 可选。将 *.lan、home.arpa 及其子域名交给系统 DNS。仅建议在可信网络按需启用，不会自动识别 Wi-Fi。 |

插件仅包含 Host 映射。分类依据是域名名单，未收录的国内站点也可能走默认解析器。应用内置 DNS 或远端代理自行解析的查询可能不经过这些映射。

## 自动更新

[更新任务](https://github.com/miaoshououdezhi/Proxy/actions/workflows/update-loon-china-alidns.yml) 按北京时间计划运行。GitHub 可能延迟执行。

- 每天 03:17 更新国内轻量版和高频精简版。
- 周一 03:17 同步更新国际例外。手动选择 main 分支运行也会更新这三份插件。
- 家庭网络插件由手工维护。任务只提交内容变化的文件。手机需在 Loon 中刷新订阅。

[生成脚本](../scripts/update_china_alidns.py) 从 [dnsmasq-china-list](https://github.com/felixonmars/dnsmasq-china-list) 中筛选基础域名，精简版再结合 [V2Fly 分类](https://github.com/v2fly/domain-list-community)、[Tranco](https://tranco-list.eu/) 和 [Cisco Umbrella](https://s3-us-west-1.amazonaws.com/umbrella-static/index.html) 的公开排名，补充国内常用 App 的接口及 CDN。国际例外保留核心域名，并同步部分服务的相关域名。已知的广告统计、测试地址和部分国际站从国内清单中排除。移除解析映射不会拦截请求。

下载或校验失败时不提交。校验涵盖条数、体积、映射冲突、重复项和相对上次的域名变动量。任务失败可在 Actions 中查看日志。上游数据可能误分类，公开排名也不能代表个人使用频率。参见[上游许可](LICENSE-dnsmasq-china-list.txt)。

## 本地验证

在仓库根目录运行以下命令。第一行执行离线测试，第二行下载公开数据并更新本地三份插件，不会推送。

```sh
python3 -m unittest discover -s scripts -p 'test_loon_dns.py' -v
python3 scripts/update_china_alidns.py --weekly
```
