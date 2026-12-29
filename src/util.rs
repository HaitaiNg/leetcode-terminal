//! Local stand-ins for LeetCode's Rust environment (ListNode, TreeNode) plus the
//! test runner used by each problem's generated `tests.rs`.

pub use serde_json::Value;
pub use std::cell::RefCell;
pub use std::rc::Rc;

use std::collections::VecDeque;
use std::io::IsTerminal;
use std::panic::{self, AssertUnwindSafe};
use std::time::Instant;

#[derive(PartialEq, Eq, Clone, Debug)]
pub struct ListNode {
    pub val: i32,
    pub next: Option<Box<ListNode>>,
}

impl ListNode {
    #[inline]
    pub fn new(val: i32) -> Self {
        ListNode { next: None, val }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct TreeNode {
    pub val: i32,
    pub left: Option<Rc<RefCell<TreeNode>>>,
    pub right: Option<Rc<RefCell<TreeNode>>>,
}

impl TreeNode {
    #[inline]
    pub fn new(val: i32) -> Self {
        TreeNode { val, left: None, right: None }
    }
}

/// Conversion between LeetCode's JSON test-case format and Rust values.
pub trait Json: Sized {
    fn from_json(v: &Value) -> Self;
    fn to_json(&self) -> Value;
}

pub fn from_json<T: Json>(v: &Value) -> T {
    T::from_json(v)
}

pub fn to_json<T: Json>(v: &T) -> Value {
    v.to_json()
}

macro_rules! json_int {
    ($($t:ty),*) => {$(
        impl Json for $t {
            fn from_json(v: &Value) -> Self {
                v.as_i64().unwrap_or_else(|| panic!("expected an integer, got {v}")) as $t
            }
            fn to_json(&self) -> Value {
                Value::from(*self as i64)
            }
        }
    )*};
}
json_int!(i32, i64, u32, usize);

impl Json for f64 {
    fn from_json(v: &Value) -> Self {
        v.as_f64().unwrap_or_else(|| panic!("expected a number, got {v}"))
    }
    fn to_json(&self) -> Value {
        Value::from(*self)
    }
}

impl Json for bool {
    fn from_json(v: &Value) -> Self {
        v.as_bool().unwrap_or_else(|| panic!("expected a boolean, got {v}"))
    }
    fn to_json(&self) -> Value {
        Value::Bool(*self)
    }
}

impl Json for String {
    fn from_json(v: &Value) -> Self {
        v.as_str().unwrap_or_else(|| panic!("expected a string, got {v}")).to_string()
    }
    fn to_json(&self) -> Value {
        Value::String(self.clone())
    }
}

impl Json for char {
    fn from_json(v: &Value) -> Self {
        let s = v.as_str().unwrap_or_else(|| panic!("expected a character, got {v}"));
        s.chars().next().unwrap_or_else(|| panic!("expected a character, got {v}"))
    }
    fn to_json(&self) -> Value {
        Value::String(self.to_string())
    }
}

impl Json for () {
    fn from_json(_: &Value) -> Self {}
    fn to_json(&self) -> Value {
        Value::Null
    }
}

impl<T: Json> Json for Vec<T> {
    fn from_json(v: &Value) -> Self {
        v.as_array()
            .unwrap_or_else(|| panic!("expected an array, got {v}"))
            .iter()
            .map(T::from_json)
            .collect()
    }
    fn to_json(&self) -> Value {
        Value::Array(self.iter().map(Json::to_json).collect())
    }
}

impl Json for Option<Box<ListNode>> {
    fn from_json(v: &Value) -> Self {
        let vals: Vec<i32> = if v.is_null() { vec![] } else { from_json(v) };
        let mut head = None;
        for &val in vals.iter().rev() {
            head = Some(Box::new(ListNode { val, next: head }));
        }
        head
    }
    fn to_json(&self) -> Value {
        let mut out = vec![];
        let mut node = self.as_deref();
        while let Some(n) = node {
            out.push(Value::from(n.val));
            node = n.next.as_deref();
        }
        Value::Array(out)
    }
}

impl Json for Option<Rc<RefCell<TreeNode>>> {
    /// Builds a tree from LeetCode's level-order format, e.g. [1,null,2,3].
    fn from_json(v: &Value) -> Self {
        let vals: Vec<Option<i32>> = match v.as_array() {
            Some(a) => a.iter().map(|x| x.as_i64().map(|n| n as i32)).collect(),
            None => vec![],
        };
        let root_val = (*vals.first()?)?;
        let root = Rc::new(RefCell::new(TreeNode::new(root_val)));
        let mut queue = VecDeque::from([root.clone()]);
        let mut i = 1;
        while i < vals.len() {
            let Some(node) = queue.pop_front() else { break };
            for left in [true, false] {
                if let Some(Some(val)) = vals.get(i) {
                    let child = Rc::new(RefCell::new(TreeNode::new(*val)));
                    queue.push_back(child.clone());
                    if left {
                        node.borrow_mut().left = Some(child);
                    } else {
                        node.borrow_mut().right = Some(child);
                    }
                }
                i += 1;
            }
        }
        Some(root)
    }
    fn to_json(&self) -> Value {
        let mut out = vec![];
        let mut queue = VecDeque::from([self.clone()]);
        while let Some(node) = queue.pop_front() {
            match node {
                None => out.push(Value::Null),
                Some(n) => {
                    let n = n.borrow();
                    out.push(Value::from(n.val));
                    queue.push_back(n.left.clone());
                    queue.push_back(n.right.clone());
                }
            }
        }
        while out.last() == Some(&Value::Null) {
            out.pop();
        }
        Value::Array(out)
    }
}

fn json_eq(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Number(x), Value::Number(y)) => match (x.as_i64(), y.as_i64()) {
            (Some(x), Some(y)) => x == y,
            _ => (x.as_f64().unwrap() - y.as_f64().unwrap()).abs() <= 1e-5,
        },
        (Value::Array(x), Value::Array(y)) => {
            x.len() == y.len() && x.iter().zip(y).all(|(x, y)| json_eq(x, y))
        }
        _ => a == b,
    }
}

/// Sorts arrays for problems whose answer may come in any order.
fn canonical(v: &Value, mode: &Value) -> Value {
    let deep = mode.as_str() == Some("deep");
    if !(mode.as_bool() == Some(true) || deep) {
        return v.clone();
    }
    match v {
        Value::Array(items) => {
            let mut items: Vec<Value> = if deep {
                items.iter().map(|x| canonical(x, mode)).collect()
            } else {
                items.clone()
            };
            items.sort_by_key(|x| x.to_string());
            Value::Array(items)
        }
        _ => v.clone(),
    }
}

fn fmt(v: &Value) -> String {
    let s = v.to_string();
    if s.len() <= 300 {
        s
    } else {
        let cut: String = s.chars().take(300).collect();
        format!("{cut}... ({} chars)", s.len())
    }
}

/// Runs every case in a problem's cases.json through `run` and reports the results.
pub fn run_cases(cases_json: &str, run: impl Fn(&[Value]) -> Value) {
    let spec: Value = serde_json::from_str(cases_json).expect("cases.json is not valid JSON");
    let mode = spec.get("unordered").cloned().unwrap_or(Value::Null);
    let tty = std::io::stdout().is_terminal() || std::env::var("LC_COLOR").as_deref() == Ok("1");
    let c = |code: &str| if tty { code.to_string() } else { String::new() };
    let (green, red, dim, yellow, reset) = (c("\x1b[32m"), c("\x1b[31m"), c("\x1b[2m"), c("\x1b[33m"), c("\x1b[0m"));

    let default_hook = panic::take_hook();
    panic::set_hook(Box::new(|_| {})); // panics are reported per case below
    let (mut passed, mut failed) = (0, 0);
    let empty = vec![];
    for (i, case) in spec["cases"].as_array().unwrap_or(&empty).iter().enumerate() {
        let i = i + 1;
        let input = case["input"].as_array().cloned().unwrap_or_default();
        let shown: Vec<String> = input.iter().map(fmt).collect();
        let shown = shown.join(", ");
        let start = Instant::now();
        let result = panic::catch_unwind(AssertUnwindSafe(|| run(&input)));
        let ms = start.elapsed().as_secs_f64() * 1000.0;
        match (result, case.get("expected")) {
            (Err(e), _) => {
                failed += 1;
                let msg = e
                    .downcast_ref::<String>()
                    .cloned()
                    .or_else(|| e.downcast_ref::<&str>().map(|s| s.to_string()))
                    .unwrap_or_else(|| "panic".into());
                println!("  {red}✗ case {i}  panicked{reset}");
                println!("      input     {shown}");
                println!("      {msg}");
            }
            (Ok(got), None) => {
                println!("  {yellow}• case {i}{reset}  {dim}{ms:.2} ms  (no expected value){reset}");
                println!("      input     {shown}");
                println!("      got       {}", fmt(&got));
            }
            (Ok(got), Some(expected)) => {
                if json_eq(&canonical(&got, &mode), &canonical(expected, &mode)) {
                    passed += 1;
                    println!("  {green}✓ case {i}{reset}  {dim}{ms:.2} ms{reset}");
                } else {
                    failed += 1;
                    println!("  {red}✗ case {i}{reset}  {dim}{ms:.2} ms{reset}");
                    println!("      input     {shown}");
                    println!("      expected  {}", fmt(expected));
                    println!("      got       {}", fmt(&got));
                }
            }
        }
    }
    panic::set_hook(default_hook);
    let color = if failed == 0 { &green } else { &red };
    println!("  {color}{passed}/{} passed{reset}", passed + failed);
    if failed > 0 {
        std::process::exit(1);
    }
}
