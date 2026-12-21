//! Declaration macro for event domain enums.
//!
//! Every event reports a stable dotted name (`"session.login_requested"`).
//! Metrics group by this name, so each variant declares its name explicitly.
//! Rust variant names stay CamelCase; the declared name is the public key.

macro_rules! event_enum {
    (
        $(#[$meta:meta])*
        $visibility:vis enum $name:ident [$prefix:literal] {
            $(
                $(#[$variant_meta:meta])*
                $variant:ident = $label:literal { $($field:ident : $field_type:ty),* $(,)? }
            ),* $(,)?
        }
    ) => {
        $(#[$meta])*
        #[derive(Debug)]
        $visibility enum $name {
            $(
                $(#[$variant_meta])*
                $variant { $($field: $field_type),* },
            )*
        }

        impl $name {
            pub fn name(&self) -> &'static str {
                match self {
                    $(Self::$variant { .. } => concat!($prefix, ".", $label),)*
                }
            }
        }
    };
    (
        $(#[$meta:meta])*
        $visibility:vis enum $name:ident [$prefix:literal] {
            $(
                $(#[$variant_meta:meta])*
                $variant:ident = $label:literal ( $($field_type:ty),* $(,)? )
            ),* $(,)?
        }
    ) => {
        $(#[$meta])*
        #[derive(Debug)]
        $visibility enum $name {
            $(
                $(#[$variant_meta])*
                $variant($($field_type),*),
            )*
        }

        impl $name {
            pub fn name(&self) -> &'static str {
                match self {
                    $(Self::$variant(..) => concat!($prefix, ".", $label),)*
                }
            }
        }
    };
}

pub(crate) use event_enum;
