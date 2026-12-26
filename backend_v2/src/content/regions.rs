//! Stable region names and wire codes. The Godot client relies on these codes.

pub const ALL: [&str; 10] = [
    "town",
    "wetlands",
    "island",
    "graveyard",
    "desert",
    "ruins2",
    "pines",
    "sobioor",
    "dragon_lair",
    "cave2",
];

/// 1-based wire code, or 0 when the name is unknown.
pub fn code(name: &str) -> u8 {
    match ALL.iter().position(|&region| region == name) {
        Some(index) => (index + 1) as u8,
        None => 0,
    }
}

/// Region name for a wire code, or an empty string when the code is unknown.
pub fn name(code: u8) -> &'static str {
    if code >= 1 && usize::from(code) <= ALL.len() {
        ALL[usize::from(code) - 1]
    } else {
        ""
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn codes_round_trip() {
        for (index, region) in ALL.iter().enumerate() {
            let code = code(region);
            assert_eq!(code, (index + 1) as u8);
            assert_eq!(name(code), *region);
        }
        assert_eq!(code("unknown"), 0);
        assert_eq!(name(0), "");
        assert_eq!(name(11), "");
    }
}
