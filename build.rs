// `lc test` sets LC_ONLY=<module> so only the problem under test is compiled.
// Without it (e.g. in your editor's rust-analyzer), every problem is compiled.
fn main() {
    println!("cargo:rerun-if-env-changed=LC_ONLY");
    if let Ok(module) = std::env::var("LC_ONLY") {
        if !module.is_empty() {
            println!("cargo:rustc-cfg=lc_only");
            println!("cargo:rustc-cfg=lc_{module}");
        }
    }
}
