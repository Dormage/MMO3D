fn main() {
    if let Err(error) = backend_v2::runtime::run() {
        eprintln!("{error:#}");
        std::process::exit(1);
    }
}
