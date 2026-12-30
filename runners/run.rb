# Runs problems/<dir>/cases.json against problems/<dir>/solution.rb.  Used by `lc test`.
require "json"
require_relative "../lcutil"

TTY = $stdout.tty?
GREEN, RED, DIM, YELLOW, RESET = TTY ? ["\e[32m", "\e[31m", "\e[2m", "\e[33m", "\e[0m"] : [""] * 5
EPS = 1e-5

# The T in "T[]" or "list<T>"; nil if t isn't a list type.
def lc_element_type(t)
  m = /\A(?:(.+)\[\]|list<(.+)>)\z/.match(t.to_s)
  m && (m[1] || m[2])
end

def lc_from_json(v, t)
  return ListNode.from_list(v) if t == "ListNode"
  return TreeNode.from_list(v) if t == "TreeNode"
  inner = lc_element_type(t)
  return v.map { |x| lc_from_json(x, inner) } if inner && v.is_a?(Array)
  v
end

def lc_to_json(x, t = nil)
  return [] if x.nil? && %w[ListNode TreeNode].include?(t)
  return x.to_list if x.is_a?(ListNode) || x.is_a?(TreeNode)
  if x.is_a?(Array)
    inner = lc_element_type(t)
    return x.map { |y| lc_to_json(y, inner) }
  end
  x
end

def lc_equal(a, b)
  if [true, false].include?(a) || [true, false].include?(b)
    return a == b
  end
  if a.is_a?(Numeric) && b.is_a?(Numeric)
    return a.is_a?(Integer) && b.is_a?(Integer) ? a == b : (a - b).abs <= EPS
  end
  if a.is_a?(Array) && b.is_a?(Array)
    return a.length == b.length && a.zip(b).all? { |x, y| lc_equal(x, y) }
  end
  a == b
end

def lc_canonical(v, mode)
  return v if !mode || !v.is_a?(Array)
  v = v.map { |x| lc_canonical(x, mode) } if mode == "deep"
  v.sort_by { |x| JSON.generate(x) }
end

def lc_fmt(v, limit = 300)
  s = JSON.generate(v)
  s.length <= limit ? s : "#{s[0, limit]}... (#{s.length} chars)"
end

def lc_norm(name)
  name.to_s.delete("_").downcase
end

pdir = ARGV[0]
spec = JSON.parse(File.read(File.join(pdir, "cases.json")))
meta = spec["meta"]
before = Object.private_instance_methods(false)
begin
  load File.join(pdir, "solution.rb")
rescue ScriptError, StandardError => e
  puts "#{e.class}: #{e.message}", e.backtrace.first(5).map { |l| "    #{l}" }
  exit 1
end

if meta["classname"]
  cls = Object.const_get(meta["classname"])
  ctor_types = (meta.dig("constructor", "params") || []).map { |p| p["type"] }
  methods = {}
  (meta["methods"] || []).each { |m| methods[m["name"]] = m }
  runner = lambda do |inp|
    ops, args = inp
    obj = cls.new(*args[0].each_with_index.map { |a, i| lc_from_json(a, ctor_types[i]) })
    out = [nil]
    ops.drop(1).zip(args.drop(1)).each do |op, a|
      m = methods[op] || {}
      types = (m["params"] || []).map { |p| p["type"] }
      name = obj.public_methods.find { |n| lc_norm(n) == lc_norm(op) } or
        raise NoMethodError, "no method matching #{op} on #{cls}"
      r = obj.public_send(name, *a.each_with_index.map { |x, i| lc_from_json(x, types[i]) })
      rtype = m.dig("return", "type")
      out << (rtype == "void" ? nil : lc_to_json(r, rtype))
    end
    out
  end
else
  defined_now = Object.private_instance_methods(false) - before
  fn = (defined_now + Object.private_instance_methods(false)).find { |n| lc_norm(n) == lc_norm(meta["name"]) }
  abort "no method matching #{meta['name']} in solution.rb" unless fn
  types = meta["params"].map { |p| p["type"] }
  ret = meta.dig("return", "type")
  runner = lambda do |inp|
    args = inp.each_with_index.map { |a, i| lc_from_json(a, types[i]) }
    result = send(fn, *args)
    ret == "void" ? lc_to_json(args[0], types[0]) : lc_to_json(result, ret)
  end
end

mode = spec["unordered"]
passed = failed = 0
spec["cases"].each_with_index do |c, idx|
  i = idx + 1
  inp = c["input"]
  err = nil
  start = Process.clock_gettime(Process::CLOCK_MONOTONIC)
  begin
    got = runner.call(inp)
  rescue StandardError, SystemStackError, NotImplementedError => e
    err = e
  end
  ms = (Process.clock_gettime(Process::CLOCK_MONOTONIC) - start) * 1000
  shown = inp.map { |x| lc_fmt(x) }.join(", ")
  if err
    failed += 1
    puts "  #{RED}✗ case #{i}  raised an exception#{RESET}"
    puts "      input     #{shown}"
    puts "      #{err.class}: #{err.message}"
    (err.backtrace || []).first(5).each { |l| puts "        #{l}" }
  elsif !c.key?("expected")
    puts "  #{YELLOW}• case #{i}#{RESET}  #{DIM}#{format('%.2f', ms)} ms  (no expected value)#{RESET}"
    puts "      input     #{shown}", "      got       #{lc_fmt(got)}"
  elsif lc_equal(lc_canonical(got, mode), lc_canonical(c["expected"], mode))
    passed += 1
    puts "  #{GREEN}✓ case #{i}#{RESET}  #{DIM}#{format('%.2f', ms)} ms#{RESET}"
  else
    failed += 1
    puts "  #{RED}✗ case #{i}#{RESET}  #{DIM}#{format('%.2f', ms)} ms#{RESET}"
    puts "      input     #{shown}"
    puts "      expected  #{lc_fmt(c['expected'])}"
    puts "      got       #{lc_fmt(got)}"
  end
end
puts "  #{failed.zero? ? GREEN : RED}#{passed}/#{passed + failed} passed#{RESET}"
exit(failed.zero? ? 0 : 1)
