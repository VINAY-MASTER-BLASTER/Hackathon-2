// Type coercion tests
console.log(1 + "2");       // "12"
console.log("3" - 1);       // 2
console.log(true + 1);      // 2
console.log(false + 1);     // 1
console.log(null + 1);      // 1
console.log("5" * 2);       // 10

// Equality
console.log(1 == "1");      // true
console.log(1 === "1");     // false
console.log(null == undefined);  // true
console.log(null === undefined); // false

// const
const PI = 3.14159;
console.log("PI: " + PI);

// for...in
let obj = { a: 1, b: 2, c: 3 };
let keys = [];
for (let k in obj) {
    keys.push(k);
}
console.log("Keys: " + keys.join(", "));

// Function expression
let multiply = function(a, b) {
    return a * b;
};
console.log("Multiply: " + multiply(6, 7));

// IIFE-like pattern
let result = (function() {
    return 42;
})();
console.log("IIFE: " + result);

// Closures
function makeCounter() {
    let count = 0;
    return function() {
        count++;
        return count;
    };
}
let counter = makeCounter();
console.log("Counter: " + counter());
console.log("Counter: " + counter());
console.log("Counter: " + counter());

// Array sort with comparator
let numbers = [10, 5, 8, 1, 7, 2];
numbers.sort((a, b) => a - b);
console.log("Sorted: " + numbers.join(", "));

// Math methods
console.log("ceil(4.3): " + Math.ceil(4.3));
console.log("floor(4.7): " + Math.floor(4.7));
console.log("round(4.5): " + Math.round(4.5));
console.log("abs(-5): " + Math.abs(-5));
console.log("max(1,2,3): " + Math.max(1, 2, 3));
console.log("min(1,2,3): " + Math.min(1, 2, 3));
console.log("pow(2,10): " + Math.pow(2, 10));

// Array concat, slice, splice
let arr1 = [1, 2, 3];
let arr2 = [4, 5, 6];
console.log("Concat: " + arr1.concat(arr2).join(", "));
console.log("Slice: " + [1,2,3,4,5].slice(1, 4).join(", "));

// try/catch
try {
    let x = undefined;
    x.property;
} catch (e) {
    console.log("Caught error");
}

// Nested arrow functions  
const compose = (f, g) => x => f(g(x));
const addOne = x => x + 1;
const double = x => x * 2;
const addOneThenDouble = compose(double, addOne);
console.log("Compose: " + addOneThenDouble(5));

// String replaceAll
console.log("a-b-c".replaceAll("-", " "));

// Object.keys, Object.values
let person = { name: "Bob", age: 30, city: "NYC" };
console.log("Keys: " + Object.keys(person).join(", "));
console.log("Values: " + Object.values(person).join(", "));

// Nullish coalescing
let val = null ?? "default";
console.log("Nullish: " + val);

// Optional default params
function greet(name = "stranger") {
    return "Hello, " + name + "!";
}
console.log(greet());
console.log(greet("Alice"));
