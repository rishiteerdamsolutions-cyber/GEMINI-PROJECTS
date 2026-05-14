(function() {
    var el = document.activeElement;
    if (!el || el === document.body) return -1;
    
    // Find all focusable elements
    var focusable = Array.from(document.querySelectorAll(
        'a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])'
    )).filter(function(node) {
        // Quick visibility check
        if (node.offsetWidth === 0 || node.offsetHeight === 0) return false;
        var style = window.getComputedStyle(node);
        if (style.display === 'none' || style.visibility === 'hidden') return false;
        return true;
    });
    
    return focusable.indexOf(el) + 1; // 1-based index
})()
