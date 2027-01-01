python3 -m venv venv

while test $# -gt 0
do
    case "$1" in
        --windows) echo "OS: Windows"
            venv\Scripts\activate
            ;;
        --mac) echo "OS: Mac"
            source venv/bin/activate
            ;;
        --debian) echo "OS: Debian"
            source venv/bin/activate
            sudo apt install -y python3-venv libxcb-cursor0
            ;;
    esac
    shift
done

pip3 install -r requirements.txt