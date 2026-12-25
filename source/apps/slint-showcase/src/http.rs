// SPDX-License-Identifier: MIT
//! Reads an HTTP answer. No unit in here: `rustc --test` runs it on a PC, see tests/run.py.

pub struct Answer<'a> { pub status: &'a str, pub body: &'a str, pub whole: bool }

/// `goodbye`: the other side ended the connection as TLS wants it, so nothing can be missing at the end.
pub fn read(text: &str, goodbye: bool) -> Answer<'_> {
    let (head, body) = text.split_once("\r\n\r\n").unwrap_or((text, ""));
    let field = |name: &str| head.lines().filter_map(|l| l.split_once(':')).find(|(k, _)| k.eq_ignore_ascii_case(name)).map(|x| x.1.trim());
    let whole = match (field("transfer-encoding"), field("content-length").map(|v| v.parse::<usize>())) {
        (Some(_), _) => chunks_end(body),
        (_, Some(Ok(n))) => body.len() >= n,
        _ => goodbye,
    };
    Answer { status: head.strip_prefix("HTTP/1.1 ").and_then(|s| s.get(..3)).unwrap_or("none"), body, whole: whole && !body.is_empty() }
}

/// Goes from chunk to chunk: the last one is empty.
fn chunks_end(mut b: &str) -> bool {
    while let Some((size, rest)) = b.split_once("\r\n") {
        let Ok(n) = usize::from_str_radix(size.split(';').next().unwrap_or("").trim(), 16) else { return false };
        if n == 0 { return rest.ends_with("\r\n") }
        let Some(next) = rest.get(n..).and_then(|r| r.strip_prefix("\r\n")) else { return false };
        b = next;
    }
    false
}

#[cfg(test)] mod tests {
    use super::read;
    const CHUNKS: &str = "HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\n0\r\n\r\n\r\n4;x=1\r\nabcd\r\n0\r\n\r\n";
    const LENGTH: &str = "HTTP/1.1 200 OK\r\ncontent-length: 4\r\n\r\nabcd";
    #[test] fn whole_only_at_the_end() {
        for t in [CHUNKS, LENGTH] {
            assert!(read(t, false).whole && read(t, true).whole);
            assert!((0..t.len()).all(|n| !read(&t[..n], false).whole && !read(&t[..n], true).whole));
        }
    }
    #[test] fn without_a_length_the_goodbye_counts() {
        let t = "HTTP/1.1 404 Not Found\r\n\r\nno";
        assert!(read(t, true).whole && !read(t, false).whole);
        assert_eq!((read(t, true).status, read(t, true).body, read("junk", true).status), ("404", "no", "none"));
    }
}
