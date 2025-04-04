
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
from flask import Flask, request, render_template, g, redirect, Response, session        # g is a namespace object storing global data/context
from datetime import datetime


tmpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=tmpl_dir)

app.secret_key = 'poopoo'

# database credentials and URI to connect to postgresql database
DATABASE_USERNAME = "ss7373"
DATABASE_PASSWRD = "392982"
DATABASE_HOST = "34.148.223.31"
DATABASEURI = f"postgresql://{DATABASE_USERNAME}:{DATABASE_PASSWRD}@{DATABASE_HOST}/proj1part2"

# creates database engine that knows how to connect to the URI above
engine = create_engine(DATABASEURI)

# example of running queries in your database
with engine.connect() as conn:
    create_table_command = ""


#
# flask middleware
#
@app.before_request
def before_request():
    # make sure user is logged in; otherwise redirect to login page
    if 'user_id' not in session and request.endpoint != 'login':
        print("hereee")
        print(session)
        return redirect('/login')

    try:
        # setup g object before each request to refer to database connection
        g.conn = engine.connect()
    except:
        print("uh oh, problem connecting to database")
        import traceback; traceback.print_exc()
        g.conn = None


@app.teardown_request
def teardown_request(exception):
    try:
        # close connection after each request
        g.conn.close()
    except Exception as e:
        pass


#
# home page: show all coffee shops in database with search bar and preference options
#
@app.route('/')
def index():
    # fetch all store data and use aggregate function to calculate rating
    query = """
                SELECT store_name, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                join review as r on cs.store_id=r.store_id
                group by store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))

    shops = cursor.fetchall()
    cursor.close()

    # use jinja templates to dynammicaly generate HTML
    context = {}
    context["shops"] = shops

    return render_template("home.html", **context)


#
# shop detail page: information, reviews, amenities, and menu
# 
@app.route('/shop/<int:store_id>')
def view_shop(store_id):
    print(store_id)

    # fetch store details
    query = f"""
                SELECT cs.store_id, store_name, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                join review as r on cs.store_id=r.store_id
                where cs.store_id={store_id}
                group by cs.store_id, store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))

    context = {}
    context["store_info"] = cursor.fetchone()

    # fetch customer reviews
    query = f"""
                select c.first_name, r.rating, r.comment, r.review_date
                from customer as c
                join review as r on c.customer_id=r.customer_id
                join coffeeshop as cs on cs.store_id=r.store_id
                where cs.store_id={store_id}
                order by r.rating;
            """
    cursor = g.conn.execute(text(query))

    context["reviews"] = cursor.fetchall()

    # fetch menu items
    query = f"""
                select item_name, price, availability
                from menuitem as mi
                join has_menu as hm on mi.menu_id=hm.menu_id
                join coffeeshop as cs on cs.store_id=hm.store_id
                where cs.store_id={store_id};
            """

    cursor = g.conn.execute(text(query))
    context["menu_items"] = cursor.fetchall()

    # fetch store amenities
    query = f"""
                select amenity_name, description
                from amenity as a
                join has_amenities as ha on a.amenity_id = ha.amenity_id
                join coffeeshop as cs on cs.store_id=ha.store_id
                where cs.store_id={store_id};
            """
        
    cursor = g.conn.execute(text(query))
    context["amenities"] = cursor.fetchall()

    return render_template("shop.html", **context)


#
# function to submit customer review: @app.route('/shop/<int:store_id>')
#
@app.route('/add_review/<int:store_id>', methods=['GET', 'POST'])
def add_review(store_id):
    if request.method == 'POST':

        # fetch id of last review to generate next review_id; since not serial datatype
        query = f"""
                    select max(review_id)
                    from review;
                """
        cursor = g.conn.execute(text(query))
        last_review_id = cursor.fetchone()[0]

        review_id = last_review_id + 1
        customer_id = session.get('user_id')
        store_id = store_id
        comment = request.form.get('comment')
        rating = int(request.form.get('rating'))

        # insert into review table
        query = f"""
                    insert into review(review_id, customer_id, store_id, comment, rating, review_date)
                    values({review_id}, {customer_id}, {store_id}, '{comment}', {rating}, CURRENT_DATE);
                """
        
        g.conn.execute(text(query))
        val = g.conn.commit()

        # insert into store_review table; relation table with meta information for coffee shops
        query = f"""
                    insert into store_review(review_id, store_id)
                    values({review_id}, {store_id});
                """
        g.conn.execute(text(query))
        val = g.conn.commit()

    return redirect(f"/shop/{store_id}")


@app.route('/customer/<int:customer_id>')
def customer_detail(customer_id):

    # fetch user information
    query = f"""
                select *
                from customer as c
                where c.customer_id={customer_id};
            """
    cursor = g.conn.execute(text(query))
    user_info = cursor.fetchone()

    # fetch all store visits of customer
    query = f"""
                select v.visit_id, v.visit_date, v.visit_time, cs.store_name, cs.address
                from visited as v
                join coffeeshop as cs on v.store_id = cs.store_id
                where v.customer_id={customer_id};
            """
    
    cursor = g.conn.execute(text(query))
    visits = cursor.fetchall()

    # calculate total visits
    query = f"""
                select count(visit_id)
                from visited as v
                where v.customer_id={customer_id};
            """
    total_visits = g.conn.execute(text(query)).fetchone()[0]

    # calculate total reviews
    query = f"""
                select count(review_id)
                from customer_review as cr
                join customer as c on c.customer_id=cr.customer_id
                where c.customer_id={customer_id};
            """
    total_reviews = g.conn.execute(text(query)).fetchone()[0]

    # calculate coffee streak
    query = f"""
                select count(visit_id)
                from visited as v
                where v.customer_id={customer_id};
            """
    streak = None

    context = {}
    context['user_info'] = user_info
    context['visits'] = visits
    context['total_reviews'] = total_reviews
    context['total_visits'] = total_visits
    context['streak'] = streak

    return render_template('customer.html', **context)


#
# login page
#
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        print('now here haha')
        return render_template("login.html")

    elif request.method == 'POST':
        email = request.form.get('email')
        print("hahaha", email)

        if not email:
            print('please enter email')
            return render_template("error.html")
        
        # check if user in database, all emails are guarenteed to be unique
        query = f"""
                    select *
                    from customer as c
                    where c.email='{email}'
                """
        
        cursor = g.conn.execute(text(query))
        user = cursor.fetchone()

        if not user:
            print("here")
            return render_template("error.html")

        # save user information in session
        session['user_id'] = user[0]
        session['user_name'] = user[2]
        session['user_email'] = user[1]

        print("going to home page")
        return redirect('/')
    
    return render_template("error.html")


#
# logout page
#
@app.route('/logout', methods=['GET'])
def logout():
    # clear the user information from the session object
    session.clear()
    session.modified = True

    return redirect('/login')


if __name__ == "__main__":
    # package for creating command line interfaces/tools
    import click

    # click based on function decorators
    @click.command()
    @click.option('--debug', is_flag=True)              # turn on debug mode
    @click.option('--threaded', is_flag=True)           # handle multiple requests concurrently
    @click.argument('HOST', default='0.0.0.0')
    @click.argument('PORT', default=8111, type=int)
    def run(debug, threaded, host, port):
        
        HOST, PORT = host, port
        print("running on %s:%d" % (HOST, PORT))
        app.run(host=HOST, port=PORT, debug=debug, threaded=threaded)

run()
