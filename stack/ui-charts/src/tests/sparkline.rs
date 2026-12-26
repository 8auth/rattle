use super::{attrs, months, texts, words};
use crate::Chart;

#[test]
fn a_sparkline_is_a_small_line_without_axes() {
    let chart = months(&[[Some(1.0), Some(3.0), None, Some(4.0)]]).sparkline(&words()).unwrap();
    assert_eq!(attrs(&chart, "line", "d"), ["M134 332L274 121.33M554 16"]);
    let marks = ["translate(134 332)", "translate(274 121.33)", "translate(554 16)"];
    assert_eq!(attrs(&chart, "mark", "transform"), marks);
    assert!(texts(&chart, "number").is_empty());
    // The label says the first, last, lowest and highest number.
    assert_eq!(texts(&chart, "label"), ["1 4 1 4"]);
    assert!(texts(&chart, "missing").is_empty());
}

#[test]
fn an_empty_sparkline_says_so_and_one_number_is_drawn() {
    let empty = Chart::new("none", "None", &[]).sparkline(&words()).unwrap();
    assert_eq!(texts(&empty, "missing"), ["No data"]);
    assert!(attrs(&empty, "mark", "transform").is_empty());
    let unknown = months(&[[None, Some(f64::NAN), Some(f64::INFINITY), Some(1e301)]]).sparkline(&words()).unwrap();
    assert_eq!(texts(&unknown, "missing"), ["No data"]);
    assert_eq!(attrs(&unknown, "line", "d"), [""]);
    let point = Chart::new("one", "One", &["Jan"]).series("Tea", &[Some(50.0)]).sparkline(&words()).unwrap();
    assert_eq!(attrs(&point, "mark", "transform"), ["translate(344 174)"]);
}

#[test]
fn a_sparkline_handles_negative_numbers() {
    let chart = months(&[[Some(-4.0), Some(-2.0), Some(0.0), Some(3.0)]]).sparkline(&words()).unwrap();
    assert!(!attrs(&chart, "line", "d").is_empty());
    assert_eq!(attrs(&chart, "mark", "transform").len(), 4);
}

#[test]
fn a_sparkline_leaves_a_gap_where_a_value_is_missing() {
    let chart = months(&[[Some(1.0), None, Some(3.0), Some(4.0)]]).sparkline(&words()).unwrap();
    assert_eq!(attrs(&chart, "line", "d"), ["M134 332M414 121.33L554 16"]);
}