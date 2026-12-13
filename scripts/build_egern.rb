# frozen_string_literal: true

# Ruby 3.1+。默认只生成模块，指定 --lists DIR 时一并从 MetaCubeX LIST 更新网段。
require 'yaml'
require 'json'
require 'ipaddr'
require 'pathname'
require 'fileutils'

ROOT = Pathname.new(__dir__).parent / 'Egern'
URL = 'https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Egern/Rules/'
SOURCES = { 'Private' => 'private', 'Telegram' => 'telegram', 'Netflix' => 'netflix',
            'Google' => 'google', 'China' => 'cn' }.freeze
POLICIES = %w[DIRECT REJECT General WI-FI Mobile Stream Social Games AI Pay Apple].freeze
IPS = %w[ip_cidr ip_cidr6].freeze
DOMAINS = %w[domain domain_suffix domain_keyword domain_wildcard domain_regex].freeze

def check(ok, msg)
  raise ArgumentError, msg unless ok
end

def reject_duplicates(node, file)
  if node.mapping?
    keys = node.children.each_slice(2).map { |k, _| k.value }
    check(keys.uniq.size == keys.size, "#{file} 第 #{node.start_line + 1} 行附近有重复键")
  end
  node.children&.each { |child| reject_duplicates(child, file) }
end

def parse(text, file)
  tree = Psych.parse_stream(text)
  check(tree.children.size == 1, "#{file} 需要单个 YAML 文档")
  reject_duplicates(tree, file)
  YAML.safe_load(text, aliases: false, filename: file.to_s)
end

def cidr(s, v6)
  check(s.is_a?(String) && s.match?(%r{\A[0-9a-fA-F:.]+/[0-9]{1,3}\z}), "无效 CIDR 格式")
  net = IPAddr.new(s)
  check(net.ipv6? == v6 && net.to_i == IPAddr.new(s.split('/').first).to_i, "地址族或网络边界错误 #{s}")
  check(net.prefix.positive?, '拒绝全网段匹配')
  [net.ipv6?, net.to_i, net.prefix]
end

def check_rules(rows, public_sets: false)
  check(rows.is_a?(Array), 'rules 必须是列表')
  rows.each_with_index do |row, i|
    msg = "规则 #{i + 1}"
    check(row.is_a?(Hash) && row.size == 1, msg)
    kind, body = row.first
    check(body.is_a?(Hash) && POLICIES.include?(body['policy']), "#{msg} 策略名错误")
    value = body['match']
    check(value.is_a?(String) && !value.strip.empty? && value == value.strip, "#{msg} 缺少 match 或含首尾空格")
    allowed = %w[match policy name]
    case kind
    when *IPS
      cidr(value, kind == 'ip_cidr6')
      check(body['no_resolve'] == true, "#{msg} 请保留 no_resolve: true")
      allowed << 'no_resolve'
    when 'rule_set'
      check(public_sets && value.start_with?('https://raw.githubusercontent.com/'), "#{msg} 远程地址有误")
      check(body['update_interval'].is_a?(Integer) && body['update_interval'] > 0, "#{msg} 更新周期错误")
      allowed << 'update_interval'
    when *DOMAINS
      if %w[domain domain_suffix].include?(kind)
        check(value.match?(/\A[[:alnum:]_-]+(?:\.[[:alnum:]_-]+)*\z/), "#{msg} 请写域名，不含通配符或 URL")
      end
    else
      raise "#{msg} 不支持的类型 #{kind}"
    end
    check((body.keys - allowed).empty?, "#{msg} 存在未知字段")
    check(!body.key?('name') || body['name'].is_a?(String), "#{msg} name 应为文字")
  end
end

def check_ips(data, file)
  check(data.is_a?(Hash) && data.keys.sort == %w[ip_cidr6_set ip_cidr_set no_resolve] &&
        data['no_resolve'] == true, "#{file} 规则集结构错误")
  IPS.map do |kind|
    nets = data.fetch("#{kind}_set")
    check(nets.is_a?(Array) && !nets.empty?, "#{file} 缺少 #{kind}")
    ids = nets.map { |s| cidr(s, kind == 'ip_cidr6') }
    check(ids.uniq.size == ids.size, "#{file} 含重复网段")
    nets.size
  end
end

def ip_text(stem, source)
  nets = source.readlines(chomp: true).map(&:strip).reject { |v| v.empty? || v.start_with?('#') }
  v6, v4 = nets.partition { |s| s.include?(':') }
  lines = ["# 由 scripts/build_egern.rb 转为 Egern 双栈规则集。",
           "# 上游 https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geoip/#{stem}.list",
           "# 上游许可见同目录 LICENSE。", 'no_resolve: true']
  [v4, v6].zip(IPS).each do |entries, kind|
    lines << "#{kind}_set:"
    entries.each { |net| lines << "  - #{net.to_json}" }
  end
  lines.join("\n") + "\n"
end

def build_module
  custom = parse((ROOT / 'Modules/Custom.yaml').read, 'Custom.yaml')
  order = parse((ROOT / 'Sources/Order.yaml').read, 'Order.yaml')
  check(custom.is_a?(Hash) && (custom.keys - %w[name real_ip_domains rules]).empty?, 'Custom.yaml 字段有误')
  real = custom.fetch('real_ip_domains')
  check(real.is_a?(Array) && real.all? { |s| s.is_a?(String) && s.match?(/\A[[:alnum:]*?._-]+\z/) }, '真实 IP 域名格式错误')
  check(real.map(&:downcase).uniq.length == real.length, 'real_ip_domains 含重复项')
  check(order.keys.sort == %w[after before], 'Order.yaml 需要 before 和 after')
  check_rules(custom.fetch('rules'))
  check_rules(order['before'] + order['after'], public_sets: true)
  rules = order['before'] + custom['rules'] + order['after']
  sets = rules.filter_map { |row| row['rule_set'] }
  check(sets.map { |v| v.fetch('name') }.uniq.size == sets.size, '规则集名称冲突')
  own = sets.map { |v| v['match'] }.select { |u| u.start_with?(URL) }
  check(own.sort == SOURCES.keys.map { |n| "#{URL}#{n}-IP.yaml" }.sort, '本仓库 IP 引用不完整')
  config = { 'name' => 'Egern Routing', 'description' => '真实 IP 例外与有序分流。修改 Modules/Custom.yaml 后自动构建。',
             'real_ip_domains' => real, 'rules' => rules }
  lines = ['# 自动生成。请编辑 Egern/Modules/Custom.yaml，不要直接修改本文件。']
  config.each do |key, val|
    if !val.is_a?(Array) || val.empty?
      lines << "#{key}: #{val.to_json}"
    elsif key == 'real_ip_domains'
      lines << "#{key}:"
      val.each { |s| lines << "  - #{s.to_json}" }
    else
      lines << "#{key}:"
      val.each_with_index do |row, i|
        lines << '  # 基础出口、广告与内网' if i == 0
        lines << '  # 个人分流' if i == order['before'].size
        lines << '  # 服务与区域分流' if i == order['before'].size + custom['rules'].size
        kind, args = row.first
        lines << "  - #{kind}:"
        args.each { |k, v| lines << "      #{k}: #{v.to_json}" }
      end
    end
  end
  result = lines.join("\n") + "\n"
  check(parse(result, 'Routing.yaml') == config, '模块输出与输入不一致')
  puts "Routing: #{real.size} real IP domains, #{custom['rules'].size} custom rules, #{sets.size} remote sets"
  result
end

check(ARGV.empty? || (ARGV.length == 2 && ARGV.first == '--lists'), '用法 ruby scripts/build_egern.rb [--lists DIR]')
input = Pathname.new(ARGV.last) unless ARGV.empty?
outputs = { (ROOT / 'Modules/Routing.yaml') => build_module }
SOURCES.each do |name, stem|
  path = ROOT / "Rules/#{name}-IP.yaml"
  old = check_ips(parse(path.read, path.basename), name) if path.file?
  if input
    text = ip_text(stem, input / "#{stem}.list")
    counts = check_ips(parse(text, path.basename), name)
    if old
      old.zip(counts).each do |last, current|
        check(current * 2 >= last, "#{name} 单一地址族网段数骤降超过一半，保留原文件")
      end
    end
    outputs[path] = text
  else
    check(old, "缺少 #{path.basename}")
    counts = old
  end
  puts "#{name}: #{counts.first} IPv4, #{counts.last} IPv6"
end
# 所有文件验证通过才落盘，工作流在一次提交中完成发布。
outputs.each do |path, text|
  next if path.file? && path.read == text
  tmp = path.sub_ext('.tmp')
  tmp.write(text)
  File.rename(tmp, path)
end
