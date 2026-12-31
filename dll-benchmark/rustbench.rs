#[no_mangle]
pub unsafe extern "C" fn rust_packed(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(3) {
        let chat = row[0] as usize;
        bins[chat] += 1;
        bins[256 + row[1] as usize] += 1;
        bins[280 + row[2] as usize] += 1;
    }
    (data.len() / 3) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_basic(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        let chat = row[0] as usize;
        bins[chat] += 1;
        bins[256 + row[1] as usize] += 1;
        bins[280 + row[2] as usize] += 1;
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_chats(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        let chat = row[0] as usize;
        bins[chat] += 1;
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_hours(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        bins[256 + row[1] as usize] += 1;
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_directions(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        bins[280 + row[2] as usize] += 1;
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_emoji(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        for j in 5..22 {
            if row[j] == 240 && row[j + 1] == 159 && row[j + 2] == 152 {
                let tail = row[j + 3] as usize;
                if (128..136).contains(&tail) {
                    bins[282 + tail - 128] += 1;
                }
            }
        }
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_streaks(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        let chat = row[0] as usize;
        let day = row[3] as u32 + row[4] as u32 * 256;
        let (last, streak, best) = (290 + chat, 546 + chat, 802 + chat);
        if bins[last] != day {
            bins[streak] = if bins[last] + 1 == day { bins[streak] + 1 } else { 1 };
            bins[last] = day;
            if bins[streak] > bins[best] {
                bins[best] = bins[streak];
            }
        }
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_with_emoji(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        let chat = row[0] as usize;
        bins[chat] += 1;
        bins[256 + row[1] as usize] += 1;
        bins[280 + row[2] as usize] += 1;
        for j in 5..22 {
            if row[j] == 240 && row[j + 1] == 159 && row[j + 2] == 152 {
                let tail = row[j + 3] as usize;
                if (128..136).contains(&tail) {
                    bins[282 + tail - 128] += 1;
                }
            }
        }
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_with_streaks(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        let chat = row[0] as usize;
        bins[chat] += 1;
        bins[256 + row[1] as usize] += 1;
        bins[280 + row[2] as usize] += 1;
        let day = row[3] as u32 + row[4] as u32 * 256;
        let (last, streak, best) = (290 + chat, 546 + chat, 802 + chat);
        if bins[last] != day {
            bins[streak] = if bins[last] + 1 == day { bins[streak] + 1 } else { 1 };
            bins[last] = day;
            if bins[streak] > bins[best] {
                bins[best] = bins[streak];
            }
        }
    }
    (data.len() / 25) as u64
}

#[no_mangle]
pub unsafe extern "C" fn rust_combined(data: *const u8, len: usize, out: *mut u32, size: usize) -> u64 {
    // The harness supplies disjoint buffers valid for the duration of this call.
    let data = unsafe { std::slice::from_raw_parts(data, len) };
    let bins = unsafe { std::slice::from_raw_parts_mut(out, size) };
    for row in data.chunks_exact(25) {
        let chat = row[0] as usize;
        bins[chat] += 1;
        bins[256 + row[1] as usize] += 1;
        bins[280 + row[2] as usize] += 1;
        let day = row[3] as u32 + row[4] as u32 * 256;
        let (last, streak, best) = (290 + chat, 546 + chat, 802 + chat);
        if bins[last] != day {
            bins[streak] = if bins[last] + 1 == day { bins[streak] + 1 } else { 1 };
            bins[last] = day;
            if bins[streak] > bins[best] {
                bins[best] = bins[streak];
            }
        }
        for j in 5..22 {
            if row[j] == 240 && row[j + 1] == 159 && row[j + 2] == 152 {
                let tail = row[j + 3] as usize;
                if (128..136).contains(&tail) {
                    bins[282 + tail - 128] += 1;
                }
            }
        }
    }
    (data.len() / 25) as u64
}
