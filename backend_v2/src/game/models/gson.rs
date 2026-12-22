//! Scalar coercions that Gson applies when it fills Java fields.
//!
//! The server's JSON request records and command classes take numbers and
//! strings with Gson's rules, which are looser than serde's. These helpers
//! cover the field types used by the wire handlers.

use serde_json::Value;

/// Gson `JsonReader.nextString` for a field value. JSON null yields a null
/// string; numbers and booleans become text. Arrays and objects fail.
pub fn string(value: &Value) -> Option<Option<String>> {
    match value {
        Value::Null => Some(None),
        Value::String(text) => Some(Some(text.clone())),
        Value::Bool(flag) => Some(Some(flag.to_string())),
        Value::Number(number) => Some(Some(number.to_string())),
        Value::Array(_) | Value::Object(_) => None,
    }
}

/// Gson `JsonReader.nextInt`: integer-valued numbers and numeric strings
/// within `i32`. A floating number is accepted only when the cast back to
/// double gives the original value.
pub fn i32(value: &Value) -> Option<i32> {
    match value {
        Value::Number(number) => {
            if let Some(integer) = number.as_i64() {
                return i32::try_from(integer).ok();
            }
            double_to_i32(number.as_f64()?)
        }
        Value::String(text) => {
            if let Ok(integer) = text.parse::<i32>() {
                return Some(integer);
            }
            double_to_i32(text.trim().parse::<f64>().ok()?)
        }
        _ => None,
    }
}

/// Gson `JsonReader.nextLong`. Integers outside `i64` fall through Gson's
/// double path, which saturates at the boundary when the cast compares equal.
pub fn i64(value: &Value) -> Option<i64> {
    match value {
        Value::Number(number) => {
            if let Some(integer) = number.as_i64() {
                return Some(integer);
            }
            if let Some(integer) = number.as_u64() {
                return double_to_i64(integer as f64);
            }
            double_to_i64(number.as_f64()?)
        }
        Value::String(text) => {
            if let Ok(integer) = text.parse::<i64>() {
                return Some(integer);
            }
            double_to_i64(text.trim().parse::<f64>().ok()?)
        }
        _ => None,
    }
}

/// Gson `JsonPrimitive.getAsInt` for a JSON number. Gson stores parsed
/// numbers as text, keeps exact integers, and narrows larger values through
/// `Long.parseLong` or `BigDecimal.intValue`. The JSON element requires a
/// number, so strings and booleans fail.
pub fn primitive_i32(value: &Value) -> Option<i32> {
    let Value::Number(number) = value else {
        return None;
    };
    if let Some(integer) = number.as_i64() {
        return Some(integer as i32);
    }
    if let Some(integer) = number.as_u64() {
        return Some(integer as i32);
    }
    let value = number.as_f64()?;
    if !value.is_finite() {
        return Some(0);
    }
    Some((value as i64) as i32)
}

/// Gson's boolean field adapter accepts `true`, `false`, and strings that
/// `Boolean.parseBoolean` reads as true. Everything else fails.
pub fn boolean(value: &Value) -> Option<bool> {
    match value {
        Value::Bool(flag) => Some(*flag),
        Value::String(text) => Some(text.eq_ignore_ascii_case("true")),
        _ => None,
    }
}

fn double_to_i32(value: f64) -> Option<i32> {
    if !value.is_finite() {
        return None;
    }
    let cast = value as i32;
    ((cast as f64) == value).then_some(cast)
}

fn double_to_i64(value: f64) -> Option<i64> {
    if !value.is_finite() {
        return None;
    }
    let cast = value as i64;
    ((cast as f64) == value).then_some(cast)
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::*;

    #[test]
    fn integer_fields_accept_gson_number_and_string_forms() {
        assert_eq!(i32(&json!(1)), Some(1));
        assert_eq!(i32(&json!(1.0)), Some(1));
        assert_eq!(i32(&json!(1e1)), Some(10));
        assert_eq!(i32(&json!(1.9)), None);
        assert_eq!(i32(&json!("1")), Some(1));
        assert_eq!(i32(&json!("1.0")), Some(1));
        assert_eq!(i32(&json!(" +1 ")), Some(1));
        assert_eq!(i32(&json!("2147483648")), None);
        assert_eq!(i32(&json!(2147483647)), Some(2147483647));
        assert_eq!(i32(&json!(null)), None);
        assert_eq!(i32(&json!(true)), None);
    }

    #[test]
    fn long_fields_match_gson_boundary_saturation() {
        assert_eq!(i64(&json!(9223372036854775808u64)), Some(i64::MAX));
        let below = serde_json::from_str::<Value>("-9223372036854775809").unwrap();
        assert_eq!(i64(&below), Some(i64::MIN));
        assert_eq!(i64(&json!(1e19)), None);
        assert_eq!(i64(&json!("9223372036854775808")), Some(i64::MAX));
        assert_eq!(i64(&json!("1.0")), Some(1));
        assert_eq!(i64(&json!("Infinity")), None);
    }

    #[test]
    fn string_and_boolean_fields_follow_gson() {
        assert_eq!(string(&json!(null)), Some(None));
        assert_eq!(string(&json!(1.5)), Some(Some("1.5".to_string())));
        assert_eq!(string(&json!(true)), Some(Some("true".to_string())));
        assert_eq!(string(&json!([1])), None);
        assert_eq!(boolean(&json!(true)), Some(true));
        assert_eq!(boolean(&json!("TRUE")), Some(true));
        assert_eq!(boolean(&json!("yes")), Some(false));
        assert_eq!(boolean(&json!(1)), None);
    }
}
