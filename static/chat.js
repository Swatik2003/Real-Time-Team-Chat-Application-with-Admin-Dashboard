const socket = io();

let currentUser = document.body.getAttribute("data-user") || "admin";
let selectedUser = null;

/* CONNECT */
socket.on("connect", () => {
    console.log("✅ Connected");
    socket.emit("join", { username: currentUser });
});

/* SELECT USER */
function selectUser(el, user){
    selectedUser = user;

    document.querySelectorAll(".user").forEach(u => u.classList.remove("active"));
    el.classList.add("active");

    document.getElementById("chatUser").innerText = user;

    document.getElementById("messages").innerHTML = "";

    loadMessages(user);
}
function deleteUser(id){
    if(confirm("Delete this user?")){
        window.location.href = "/delete-user/" + id;
    }
}

/* LOAD MESSAGES */
function loadMessages(user){
    fetch(`/get_messages/${user}`)
    .then(res => res.json())
    .then(data => {
        const box = document.getElementById("messages");
        box.innerHTML = "";

        data.forEach(m => addMessage(m.sender, m.text));
    });
}

/* ADD MESSAGE */
function addMessage(sender, text){
    const div = document.createElement("div");

    div.classList.add("msg", sender === currentUser ? "me" : "other");
    div.innerText = text;

    const box = document.getElementById("messages");
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
}

/* SEND MESSAGE */
function sendMessage(){
    const input = document.getElementById("msgInput");
    const msg = input.value.trim();

    if(!selectedUser){
        alert("Select user first");
        return;
    }

    if(msg === "") return;

    socket.emit("send_message", {
        sender: currentUser,
        receiver: selectedUser,
        text: msg
    });

    input.value = "";
}

/* RECEIVE MESSAGE */
socket.on("receive_message", (data) => {

    console.log("📩 Received:", data);

    if(!selectedUser) return;

    // ✅ FIXED LOGIC
    if(
        (data.sender === selectedUser && data.receiver === currentUser) ||
        (data.sender === currentUser && data.receiver === selectedUser)
    ){
        addMessage(data.sender, data.text);
    }
});

/* SEARCH USERS */
function searchUser(val){
    document.querySelectorAll(".user").forEach(u=>{
        u.style.display = u.innerText.toLowerCase().includes(val.toLowerCase())
            ? "block"
            : "none";
    });
}

/* TEAM (FIXED BACKEND MATCH) */
function addTeam(){
    const name = document.getElementById("teamName").value;
    const desc = document.getElementById("teamDesc").value;

    const members = Array.from(document.getElementById("teamMembers").selectedOptions)
        .map(o => o.value);

    fetch('/create-team',{   // ✅ FIXED ROUTE
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({name,description:desc,members})
    })
    .then(()=>alert("✅ Team Created"))
    .then(()=>location.reload());
}