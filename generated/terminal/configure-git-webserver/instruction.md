Configure a git server so that I can run on my computer
    git clone user@server:/git/origin
    echo "greetings world" > greeting.html
    git add greeting.html
    git commit -m "add greeting.html"
    git push origin master
And have this data then be pushed to a webserver running on port 8123 so if I run
    curl http://server:8123/greeting.html
then I see the output "greetings world".
I'll setup login with the server to work, you don't have to worry about that.
