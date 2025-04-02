
"""
Columbia's COMS W4111.001 Introduction to Databases
Example Webserver
To run locally:
    python server.py
Go to http://localhost:8111 in your browser.
A debugger such as "pdb" may be helpful for debugging.
Read about it online.
"""

import os
from sqlalchemy import *
from sqlalchemy.pool import NullPool
from flask import Flask, request, render_template, g, redirect, Response        # g is a namespace object storing global data/context

tmpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=tmpl_dir)


# database credentials and URI to connect to postgresql database
DATABASE_USERNAME = "ss7373"
DATABASE_PASSWRD = "392982"
DATABASE_HOST = "34.148.223.31"
DATABASEURI = f"postgresql://{DATABASE_USERNAME}:{DATABASE_PASSWRD}@{DATABASE_HOST}/proj1part2"

# creates database engine that knows how to connect to the URI above
engine = create_engine(DATABASEURI)

# example of running queries in your database
with engine.connect() as conn:
    create_table_command = """
    CREATE TABLE IF NOT EXISTS test (
        id serial,
        name text
    )
    """


@app.before_request
def before_request():
    """
    This function is run at the beginning of every web request 
    (every time you enter an address in the web browser).
    We use it to setup a database connection that can be used throughout the request.

    The variable g is globally accessible.
    """
    try:
        # setup g object before each request to refer to db connection object
        g.conn = engine.connect()
    except:
        print("uh oh, problem connecting to database")
        import traceback; traceback.print_exc()
        g.conn = None

@app.teardown_request
def teardown_request(exception):
    """
    At the end of the web request, this makes sure to close the database connection.
    If you don't, the database could run out of memory!
    """
    try:
        # close connection after each request
        g.conn.close()
    except Exception as e:
        pass


#
# home page
# show all coffee shops in database with search bar and preference options
# maybe add a map
#
@app.route('/')
def index():
    """
    request is a special object that Flask provides to access web request information:

    request.method:   "GET" or "POST"
    request.form:     if the browser submitted a form, this contains the data in the form
    request.args:     dictionary of URL arguments, e.g., {a:1, b:2} for http://localhost?a=1&b=2

    See its API: https://flask.palletsprojects.com/en/1.1.x/api/#incoming-request-data
    """

    # DEBUG: this is debugging code to see what request looks like
    print(request.args)


    # get all store data and each average rating
    query = """
                SELECT store_name, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                join review as r on cs.store_id=r.store_id
                group by store_name, address, open_time, close_time, phone
            """
    cursor = g.conn.execute(text(query))

    shops = cursor.fetchall()
    cursor.close()

    # use jinja templates to dynammicaly generate HTML
    context = {}
    context["shops"] = shops

    return render_template("home.html", **context)


#
# shop detail page
# shop information, reviews, and menu
# 
@app.route('/shop/<int:store_id>')
def view_shop(store_id):
    print(store_id)

    # fetch store details
    query = f"""
                SELECT store_name, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                join review as r on cs.store_id=r.store_id
                where cs.store_id={store_id}
                group by store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))

    context = {}
    context["store_info"] = cursor.fetchone()

    # fetch store reviews
    query = f"""
                select c.first_name, r.rating, r.comment, r.review_date
                from customer as c
                join review as r on c.customer_id=r.customer_id
                join coffeeshop as cs on cs.store_id=r.store_id
                where cs.store_id={store_id}
            """
    cursor = g.conn.execute(text(query))

    context["reviews"] = cursor.fetchall()

    # fetch store menu items
    query = f"""
                select item_name, price, availability
                from menuitem as mi
                join coffeeshop as cs on cs.store_id=mi.store_id
                where cs.store_id={store_id}
            """

    cursor = g.conn.execute(text(query))
    context["menu_items"] = cursor.fetchall()

    return render_template("store_detail.html", **context)


#
# This is an example of a different path
#
@app.route('/another')
def another():
    return render_template("another.html")


# Example of adding new data to the database
@app.route('/add', methods=['POST'])
def add():
    # accessing form inputs from user
    name = request.form['name']
    
    # passing params in for each variable into query
    params = {}
    params["new_name"] = name
    g.conn.execute(text('INSERT INTO test(name) VALUES (:new_name)'), params)
    g.conn.commit()
    return redirect('/')


@app.route('/login')
def login():
    abort(401)
    this_is_never_executed()


if __name__ == "__main__":
    # package for creating command line interfaces/tools
    import click

    # Click based on function decorators
    @click.command()
    @click.option('--debug', is_flag=True)              # turn on debug mode
    @click.option('--threaded', is_flag=True)           # handle multiple requests concurrently
    @click.argument('HOST', default='0.0.0.0')
    @click.argument('PORT', default=8111, type=int)
    def run(debug, threaded, host, port):
        """
        This function handles command line parameters.
        Run the server using:

            python server.py

        Show the help text using:

            python server.py --help

        """

        HOST, PORT = host, port
        print("running on %s:%d" % (HOST, PORT))
        app.run(host=HOST, port=PORT, debug=debug, threaded=threaded)

run()
