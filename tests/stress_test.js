// Arrow functions + map/filter/reduce
let nums = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
let evens = nums.filter(n => n % 2 === 0);
console.log("Evens: " + evens.join(", "));

let doubled = nums.map(n => n * 2);
console.log("Doubled: " + doubled.join(", "));

let sum = nums.reduce((acc, n) => acc + n, 0);
console.log("Sum: " + sum);

// Template literals
let name = "World";
let greeting = `Hello, ${name}!`;
console.log(greeting);

// Destructuring
let [a, b, ...rest] = [10, 20, 30, 40, 50];
console.log("a=" + a + " b=" + b + " rest=" + rest.join(","));

// Object destructuring
let { x, y, z = 99 } = { x: 1, y: 2 };
console.log("x=" + x + " y=" + y + " z=" + z);

// Switch statement
let day = 3;
switch (day) {
    case 1: console.log("Monday"); break;
    case 2: console.log("Tuesday"); break;
    case 3: console.log("Wednesday"); break;
    default: console.log("Other");
}

// do...while
let count = 0;
do {
    count++;
} while (count < 5);
console.log("Count: " + count);

// Ternary
let age = 20;
let status = age >= 18 ? "Adult" : "Minor";
console.log("Status: " + status);

// String methods
let text = "  Hello, JavaScript!  ";
console.log(text.trim());
console.log(text.trim().toUpperCase());
console.log(text.trim().toLowerCase());
console.log("JavaScript".includes("Script"));
console.log("JavaScript".startsWith("Java"));
console.log("JavaScript".endsWith("Script"));
console.log("JavaScript".indexOf("Script"));
console.log("JavaScript".slice(4));
console.log("hello".repeat(3));
console.log("Hello World".replace("World", "JS"));

// Array methods
let arr = [3, 1, 4, 1, 5, 9, 2, 6];
console.log("Some > 8: " + arr.some(x => x > 8));
console.log("Every > 0: " + arr.every(x => x > 0));
let found = arr.find(x => x > 4);
console.log("First > 4: " + found);
console.log("Includes 5: " + arr.includes(5));
console.log("IndexOf 9: " + arr.indexOf(9));

// Spread in function call
const add = (a, b, c) => a + b + c;
let args = [1, 2, 3];
console.log("Spread call: " + add(...args));

// Callback functions
function applyOp(a, b, op) {
    return op(a, b);
}
console.log("Callback: " + applyOp(10, 5, (a, b) => a - b));

// typeof
console.log(typeof 42);
console.log(typeof "hello");
console.log(typeof true);
console.log(typeof undefined);

// for...of
let total = 0;
for (let v of [10, 20, 30]) {
    total += v;
}
console.log("For-of total: " + total);

// Nested objects
let person = {
    name: "Alice",
    greet() {
        return "Hi, I'm " + this.name;
    }
};
console.log(person.greet());

// Chained array methods
let result = [1, 2, 3, 4, 5]
    .filter(n => n % 2 !== 0)
    .map(n => n * n)
    .reduce((a, b) => a + b, 0);
console.log("Chained: " + result);
